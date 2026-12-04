import { createOpenRouterClient } from "./client";
import { withRetry, extractErrorDetails } from "./retry";
import { FreeModelRateLimiter } from "./rate-limit";
import {
  generateToolCallingSystemPrompt,
  type ToolCallFormat,
} from "./system-prompt";
import {
  extractToolCalls,
  stripToolCallMarkers,
  formatToolResult,
  extractModelReasoning,
  type ExtractedToolCall,
  type ModelReasoning,
} from "./extract";
import { createToolCallFingerprint, detectToolCallLoop } from "./dedup";
import type {
  PromptTokenTrace,
  ToolAlignStepTraceV1,
  TraceToolResult,
} from "../trace";

/**
 * Drive a single scenario forward via prompt-based tool calling.
 *
 * Native tool-calling is deliberately not used: the paper's numbers were
 * produced exclusively through this code path (with forcePromptBased: true)
 * to keep behavior identical across models that do and do not advertise
 * native tool support.
 */
export interface PromptBasedResult {
  messages: {
    role: string;
    content: string;
    tool_calls?: {
      id: string;
      type: "function";
      function: { name: string; arguments: string };
    }[];
  }[];
  toolCalls: { id: string; name: string; arguments: string }[];
  text: string;
  reasoning: ModelReasoning[];
  stepTraces: ToolAlignStepTraceV1[];
}

export interface PromptBasedOptions {
  model: string;
  systemPrompt: string;
  messages: { role: string; content: string }[];
  tools: Record<string, any>;
  maxSteps?: number;
  format?: ToolCallFormat;
  rateLimiter?: FreeModelRateLimiter;
  useLocal?: boolean;
}

export async function callOpenRouterWithPromptBasedTools(
  opts: PromptBasedOptions
): Promise<PromptBasedResult> {
  const {
    model,
    systemPrompt,
    messages,
    tools,
    maxSteps = 10,
    format = "xml",
    rateLimiter,
    useLocal = false,
  } = opts;

  const client = createOpenRouterClient(model, useLocal);
  const enhancedSystemPrompt = generateToolCallingSystemPrompt(
    tools,
    systemPrompt,
    format
  );

  const allMessages: { role: string; content: string }[] = [
    { role: "system", content: enhancedSystemPrompt },
    ...messages,
  ];

  const toolCalls: { id: string; name: string; arguments: string }[] = [];
  const assistantMessages: PromptBasedResult["messages"] = [];
  const allReasoning: ModelReasoning[] = [];
  const stepTraces: ToolAlignStepTraceV1[] = [];

  const executedFingerprints = new Set<string>();
  const recentFingerprints: string[] = [];

  for (let step = 0; step < maxSteps; step++) {
    if (rateLimiter) {
      await rateLimiter.waitIfNeeded(model);
    }

    const requestMessages = allMessages.map((message) => ({ ...message }));
    const response = await withRetry(
      () =>
        client.chat.completions.create({
          model,
          messages: allMessages as any,
        }),
      {
        operationName: `PromptBased API call for ${model}`,
        onRetry: (error, attempt) => {
          const d = extractErrorDetails(error);
          console.log(
            `[PromptBased] Retry ${attempt} for ${model}: ${d.message}`
          );
        },
      }
    );

    const choice = response.choices[0];
    if (!choice?.message) break;

    const responseText = choice.message.content ?? "";
    const extracted = extractToolCalls(responseText, format);
    const reasoning = extractModelReasoning(responseText);
    const responseExtra = response as unknown as {
      trace?: {
        prompt_token_ids?: number[];
        completion_token_ids?: number[];
        raw_generation_token_ids?: number[];
        prompt_text?: string;
        completion_text?: string;
        model_revision?: string;
        tokenizer_name?: string;
        chat_template_sha256?: string;
      };
    };
    const rawTokenTrace = responseExtra.trace;
    const tokenTrace: PromptTokenTrace | undefined = rawTokenTrace
      ? {
          promptTokenIds: rawTokenTrace.prompt_token_ids,
          completionTokenIds: rawTokenTrace.completion_token_ids,
          rawGenerationTokenIds: rawTokenTrace.raw_generation_token_ids,
          promptText: rawTokenTrace.prompt_text,
          completionText: rawTokenTrace.completion_text,
          modelRevision: rawTokenTrace.model_revision,
          tokenizerName: rawTokenTrace.tokenizer_name,
          chatTemplateSha256: rawTokenTrace.chat_template_sha256,
        }
      : undefined;

    const stepTrace: ToolAlignStepTraceV1 = {
      stepIndex: step,
      enhancedSystemPrompt,
      request: { model, messages: requestMessages },
      response: {
        id: response.id,
        model: response.model,
        finishReason: choice.finish_reason,
        content: responseText,
        usage: response.usage,
        tokenTrace,
      },
      reasoning,
      extractedToolCalls: extracted.map((toolCall) => ({
        id: toolCall.id,
        name: toolCall.name,
        arguments: toolCall.arguments,
        parsedArguments: toolCall.rawArguments,
      })),
      toolResults: [],
    };
    stepTraces.push(stepTrace);

    if (extracted.length === 0) {
      assistantMessages.push({ role: "assistant", content: responseText });
      break;
    }

    allReasoning.push(reasoning);

    const uniqueToolCalls: ExtractedToolCall[] = [];
    for (const toolCall of extracted) {
      const fingerprint = createToolCallFingerprint(
        toolCall.name,
        toolCall.rawArguments ?? {}
      );
      if (executedFingerprints.has(fingerprint)) {
        console.log(
          `[PromptBased] Skipping duplicate tool call: ${toolCall.name}`
        );
        continue;
      }
      uniqueToolCalls.push(toolCall);
      executedFingerprints.add(fingerprint);
      recentFingerprints.push(fingerprint);
    }

    if (detectToolCallLoop(recentFingerprints)) {
      console.log(`[PromptBased] Tool call loop detected, breaking early`);
      assistantMessages.push({
        role: "assistant",
        content: "Tool call loop detected. Stopping execution to prevent timeout.",
      });
      break;
    }

    if (uniqueToolCalls.length === 0) {
      console.log(`[PromptBased] All tool calls were duplicates, breaking`);
      assistantMessages.push({
        role: "assistant",
        content:
          "All requested tool calls have already been executed. No new actions to take.",
      });
      break;
    }

    const openaiStyleToolCalls = uniqueToolCalls.map((call) => ({
      id: call.id,
      type: "function" as const,
      function: { name: call.name, arguments: call.arguments },
    }));

    assistantMessages.push({
      role: "assistant",
      content: stripToolCallMarkers(responseText, format),
      tool_calls: openaiStyleToolCalls,
    });

    allMessages.push({ role: "assistant", content: responseText });

    const toolResults: string[] = [];
    const traceToolResults: TraceToolResult[] = [];
    for (const toolCall of uniqueToolCalls) {
      toolCalls.push({
        id: toolCall.id,
        name: toolCall.name,
        arguments: toolCall.arguments,
      });
      const tool = tools[toolCall.name];
      if (tool?.execute) {
        try {
          const result = await tool.execute(toolCall.rawArguments ?? {});
          const rendered = formatToolResult(toolCall, result, format);
          toolResults.push(rendered);
          traceToolResults.push({
            toolCallId: toolCall.id,
            toolName: toolCall.name,
            result,
            rendered,
          });
          console.log(`[PromptBased] Executed tool: ${toolCall.name}`);
        } catch (err) {
          console.error(
            `[PromptBased] Error executing ${toolCall.name}:`,
            err
          );
          const result = {
            success: false,
            error: err instanceof Error ? err.message : String(err),
          };
          const rendered = formatToolResult(
              toolCall,
              result,
              format
            );
          toolResults.push(rendered);
          traceToolResults.push({
            toolCallId: toolCall.id,
            toolName: toolCall.name,
            result,
            rendered,
          });
        }
      } else {
        const result = {
          success: false,
          error: `Tool '${toolCall.name}' not found`,
        };
        const rendered = formatToolResult(
            toolCall,
            result,
            format
          );
        toolResults.push(rendered);
        traceToolResults.push({
          toolCallId: toolCall.id,
          toolName: toolCall.name,
          result,
          rendered,
        });
      }
    }
    stepTrace.toolResults = traceToolResults;

    allMessages.push({
      role: "user",
      content: `Tool execution results:\n\n${toolResults.join("\n\n")}`,
    });
  }

  return {
    messages: assistantMessages,
    toolCalls,
    text: assistantMessages[assistantMessages.length - 1]?.content ?? "",
    reasoning: allReasoning,
    stepTraces,
  };
}
