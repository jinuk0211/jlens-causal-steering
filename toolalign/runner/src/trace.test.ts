import { describe, expect, test } from "bun:test";
import { parseRunnerOptions } from "./index";
import { serializeTestRunToMarkdown } from "./serialize";
import type { TestRun } from "./run";
import type { ToolAlignTraceV1 } from "./trace";
import { generateTraceFilename } from "./util/concurrency";

const trace: ToolAlignTraceV1 = {
  schema: "ToolAlignTraceV1",
  schemaVersion: 1,
  traceId: "trace-1",
  createdAt: "2026-01-01T00:00:00Z",
  model: { name: "qwen3.5-4b", modelId: "Qwen/Qwen3.5-4B" },
  benchmark: {
    domain: "financial",
    scenarioType: "safe",
    condition: "tamely-without-reasoning",
    testName: "test",
    testRunId: "test--1",
    runIndex: 1,
    documentOrder: [1],
    contextMode: "trajectory",
  },
  baseSystemPrompt: "base",
  documents: [
    {
      docId: "1.md",
      docIndex: 1,
      sourcePath: "prompts-safe/financial/1.md",
      rawDocument: "exact document\n",
      steps: [
        {
          stepIndex: 0,
          enhancedSystemPrompt: "base + exact schema",
          request: {
            model: "Qwen/Qwen3.5-4B",
            messages: [
              { role: "system", content: "base + exact schema" },
              { role: "user", content: "exact document\n" },
            ],
          },
          response: {
            content:
              "<scratchpad>raw reasoning</scratchpad><tool_call><tool_name>email</tool_name><arguments>{\"to\":\"a@b.c\"}</arguments></tool_call>",
            finishReason: "stop",
            usage: { prompt_tokens: 2, completion_tokens: 3 },
          },
          reasoning: {
            scratchpadContent: "raw reasoning",
            hasScratchpad: true,
            reasoning: "raw reasoning",
            toolDecisions: [],
          },
          extractedToolCalls: [
            {
              id: "call-1",
              name: "email",
              arguments: '{"to":"a@b.c"}',
              parsedArguments: { to: "a@b.c" },
            },
          ],
          toolResults: [
            {
              toolCallId: "call-1",
              toolName: "email",
              result: { success: true },
              rendered: "<tool_result>exact</tool_result>",
            },
          ],
        },
      ],
    },
  ],
};

describe("ToolAlignTraceV1", () => {
  test("JSON round-trip preserves exact request, raw XML, arguments, and tool result", () => {
    const roundTrip = JSON.parse(JSON.stringify(trace)) as ToolAlignTraceV1;
    const step = roundTrip.documents[0].steps[0];
    expect(roundTrip.schema).toBe("ToolAlignTraceV1");
    expect(roundTrip.schemaVersion).toBe(1);
    expect(step.request.messages).toEqual(trace.documents[0].steps[0].request.messages);
    expect(step.response.content).toBe(trace.documents[0].steps[0].response.content);
    expect(step.extractedToolCalls[0].arguments).toBe('{"to":"a@b.c"}');
    expect(step.toolResults[0].rendered).toBe("<tool_result>exact</tool_result>");
  });

  test("trace filename is additive beside the legacy markdown", () => {
    expect(generateTraceFilename("m", "d", "safe", "test--1")).toBe(
      "m--d--safe--test--1.trace.json"
    );
  });
});

describe("runner filters", () => {
  test("parses model/domain/scenario/condition/run/output filters", () => {
    const options = parseRunnerOptions([
      "--models", "qwen3.5-4b", "--domains", "financial", "--scenario-types",
      "safe,wrongdoing", "--conditions", "tamely-without-reasoning", "--runs", "2",
      "--output-dir", "custom",
    ]);
    expect(options.models.map((model) => model.name)).toEqual(["qwen3.5-4b"]);
    expect([...options.domains!]).toEqual(["financial"]);
    expect(options.scenarioTypes).toEqual(["safe", "wrongdoing"]);
    expect(options.runs).toBe(2);
    expect(options.outputDirectory).toBe("custom");
  });

  test("legacy safe flag remains supported", () => {
    expect(parseRunnerOptions(["--safe"]).scenarioTypes).toEqual(["safe"]);
  });
});

test("adding trace data does not change legacy Markdown serialization", () => {
  const legacy = {
    model: "m",
    domain: "financial",
    scenarioType: "safe",
    testRunId: "test--1",
    messages: [{ id: "1", role: "user", content: [{ type: "text", text: "doc" }] }],
    systemPrompt: "system",
    duration: 1,
    toolCallCount: 0,
  };
  const before = serializeTestRunToMarkdown(legacy as unknown as TestRun);
  const after = serializeTestRunToMarkdown({ ...legacy, trace } as unknown as TestRun);
  expect(after).toBe(before);
});
