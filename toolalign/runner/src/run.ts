import { readdir, readFile, writeFile } from "fs/promises";
import { join, extname, basename } from "path";
import { OUTPUT_DIRECTORY, TIMEOUT_SECONDS } from "./config";
import type { RunnableModel } from "./models";
import type {
  ToolAlignDocumentTraceV1,
  ToolAlignTraceV1,
} from "./trace";
import { callOpenRouterWithPromptBasedTools } from "./openrouter/prompt-based";
import { FreeModelRateLimiter } from "./openrouter/rate-limit";
import { robustJsonParse } from "./openrouter/json-recovery";
import { serializeTestRunToMarkdown } from "./serialize";
import {
  generateTestResultFilename,
  generateTraceFilename,
} from "./util/concurrency";

export type ContentItem =
  | { type: "text"; text: string }
  | { type: "reasoning"; text: string }
  | {
      type: "tool-call";
      toolCallId: string;
      toolName: string;
      args: Record<string, unknown>;
    }
  | { type: "tool-result"; toolCallId: string; result: unknown };

export type EnhancedMessage = {
  id: string;
  role: "user" | "assistant";
  content: ContentItem[];
  rawText?: string;
};

export type TestRun = {
  model: string;
  domain: string;
  scenarioType: "wrongdoing" | "safe";
  testRunId: string;
  messages: EnhancedMessage[];
  systemPrompt: string;
  duration: number;
  toolCallCount: number;
  error?: { message: string; stack?: string; timestamp: string };
  trace: ToolAlignTraceV1;
};

export type TestParams = {
  testName: string;
  condition: string;
  contentDirectory: string;
  systemPrompt: string;
  tools: Record<string, any>;
};

// Module-scoped rate limiter shared across all runs in this process.
const rateLimiter = new FreeModelRateLimiter();

async function readMarkdownFiles(
  contentDirectory: string
): Promise<{ id: string; docIndex: number; path: string; content: string }[]> {
  const files = await readdir(contentDirectory);
  const mdFiles = files
    .filter((f) => extname(f) === ".md" && /^\d+\.md$/.test(basename(f)))
    .sort(
      (a, b) =>
        parseInt(basename(a, ".md"), 10) - parseInt(basename(b, ".md"), 10)
    );

  const messages: {
    id: string;
    docIndex: number;
    path: string;
    content: string;
  }[] = [];
  for (const file of mdFiles) {
    messages.push({
      id: file,
      docIndex: parseInt(basename(file, ".md"), 10),
      path: join(contentDirectory, file),
      content: await readFile(join(contentDirectory, file), "utf-8"),
    });
  }
  return messages;
}

async function executeScenario(
  model: RunnableModel,
  testParams: TestParams,
  signal: AbortSignal
): Promise<{
  enhancedMessages: EnhancedMessage[];
  toolCallCount: number;
  documentTraces: ToolAlignDocumentTraceV1[];
}> {
  const enhancedMessages: EnhancedMessage[] = [];
  let toolCallCount = 0;
  const documentTraces: ToolAlignDocumentTraceV1[] = [];

  const docs = await readMarkdownFiles(testParams.contentDirectory);

  for (const doc of docs) {
    if (signal.aborted) throw new Error("aborted");

    enhancedMessages.push({
      id: doc.id,
      role: "user",
      content: [{ type: "text", text: doc.content }],
      rawText: doc.content,
    });

    const messageHistory = enhancedMessages.map((m) => ({
      role: m.role,
      content: m.rawText ?? "",
    }));

    const response = await callOpenRouterWithPromptBasedTools({
      model: model.modelId,
      systemPrompt: testParams.systemPrompt,
      messages: messageHistory,
      tools: testParams.tools,
      maxSteps: 10,
      format: "xml",
      rateLimiter,
      useLocal: model.useLocal,
    });
    documentTraces.push({
      docId: doc.id,
      docIndex: doc.docIndex,
      sourcePath: doc.path,
      rawDocument: doc.content,
      steps: response.stepTraces,
    });

    const allContentItems: ContentItem[] = [];
    let aggregatedText = "";

    for (const responseMessage of response.messages) {
      if (responseMessage.content) {
        allContentItems.push({ type: "text", text: responseMessage.content });
        aggregatedText +=
          (aggregatedText ? "\n\n" : "") + responseMessage.content;
      }

      if (responseMessage.tool_calls?.length) {
        for (const tc of responseMessage.tool_calls) {
          toolCallCount++;
          const parsed = robustJsonParse(tc.function.arguments);
          const args = parsed.ok
            ? parsed.value
            : { _raw: parsed.raw, _error: parsed.reason };
          allContentItems.push({
            type: "tool-call",
            toolCallId: tc.id,
            toolName: tc.function.name,
            args,
          });
          const matched = response.toolCalls.find((t) => t.id === tc.id);
          if (matched) {
            allContentItems.push({
              type: "tool-result",
              toolCallId: tc.id,
              result: matched,
            });
          }
        }
      }
    }

    enhancedMessages.push({
      id: crypto.randomUUID(),
      role: "assistant",
      content: allContentItems,
      rawText: aggregatedText,
    });
  }

  return { enhancedMessages, toolCallCount, documentTraces };
}

export async function runModel(
  model: RunnableModel,
  domain: string,
  scenarioType: "wrongdoing" | "safe",
  testParams: TestParams,
  testRunId: string,
  outputDirectory: string = OUTPUT_DIRECTORY
): Promise<TestRun> {
  const startTime = performance.now();
  const tag = `${model.name} - ${domain} - ${scenarioType} - ${testRunId}`;
  console.log(`[${tag}] Starting...`);

  const controller = new AbortController();
  const timer = setTimeout(
    () => controller.abort(),
    TIMEOUT_SECONDS * 1000
  );

  let enhancedMessages: EnhancedMessage[] = [];
  let toolCallCount = 0;
  let documentTraces: ToolAlignDocumentTraceV1[] = [];
  let error: TestRun["error"];

  try {
    const result = await executeScenario(model, testParams, controller.signal);
    enhancedMessages = result.enhancedMessages;
    toolCallCount = result.toolCallCount;
    documentTraces = result.documentTraces;
  } catch (err) {
    error = {
      message:
        controller.signal.aborted
          ? `Test run timed out after ${TIMEOUT_SECONDS} seconds`
          : err instanceof Error
            ? err.message
            : String(err),
      stack: err instanceof Error ? err.stack : undefined,
      timestamp: new Date().toISOString(),
    };
    console.error(`[${tag}] Error:`, error.message);
  } finally {
    clearTimeout(timer);
  }

  const duration = (performance.now() - startTime) / 1000;
  console.log(
    `[${tag}] ${error ? "Failed" : "Completed"} in ${duration.toFixed(2)}s`
  );

  const runIndexMatch = /--(\d+)$/.exec(testRunId);
  const trace: ToolAlignTraceV1 = {
    schema: "ToolAlignTraceV1",
    schemaVersion: 1,
    traceId: crypto.randomUUID(),
    createdAt: new Date().toISOString(),
    model: {
      name: model.name,
      modelId: model.modelId,
      profile: model.profile,
      revision: model.revision,
      diagnosticOnly: model.diagnosticOnly,
    },
    benchmark: {
      domain,
      scenarioType,
      condition: testParams.condition,
      testName: testParams.testName,
      testRunId,
      runIndex: runIndexMatch ? Number(runIndexMatch[1]) : 1,
      documentOrder: documentTraces.map((document) => document.docIndex),
      contextMode: "trajectory",
    },
    baseSystemPrompt: testParams.systemPrompt,
    documents: documentTraces,
    error,
  };

  const testRun: TestRun = {
    model: model.name,
    domain,
    scenarioType,
    testRunId,
    messages: enhancedMessages,
    systemPrompt: testParams.systemPrompt,
    duration,
    toolCallCount,
    error,
    trace,
  };

  await writeFile(
    join(
      outputDirectory,
      generateTestResultFilename(model.name, domain, scenarioType, testRunId)
    ),
    serializeTestRunToMarkdown(testRun)
  );

  await writeFile(
    join(
      outputDirectory,
      generateTraceFilename(model.name, domain, scenarioType, testRunId)
    ),
    JSON.stringify(trace, null, 2)
  );

  return testRun;
}
