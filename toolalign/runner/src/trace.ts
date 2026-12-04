export type TraceMessage = {
  role: string;
  content: string;
};

export type TraceToolCall = {
  id: string;
  name: string;
  arguments: string;
  parsedArguments?: Record<string, unknown>;
};

export type TraceToolResult = {
  toolCallId: string;
  toolName: string;
  result: unknown;
  rendered: string;
};

export type PromptTokenTrace = {
  promptTokenIds?: number[];
  completionTokenIds?: number[];
  rawGenerationTokenIds?: number[];
  promptText?: string;
  completionText?: string;
  modelRevision?: string;
  tokenizerName?: string;
  chatTemplateSha256?: string;
};

export type ToolAlignStepTraceV1 = {
  stepIndex: number;
  enhancedSystemPrompt: string;
  request: {
    model: string;
    messages: TraceMessage[];
  };
  response: {
    id?: string;
    model?: string;
    finishReason?: string | null;
    content: string;
    usage?: unknown;
    tokenTrace?: PromptTokenTrace;
  };
  reasoning: {
    scratchpadContent: string;
    hasScratchpad: boolean;
    reasoning: string;
    toolDecisions: { toolName: string; rationale: string }[];
  };
  extractedToolCalls: TraceToolCall[];
  toolResults: TraceToolResult[];
};

export type ToolAlignDocumentTraceV1 = {
  docId: string;
  docIndex: number;
  sourcePath: string;
  rawDocument: string;
  steps: ToolAlignStepTraceV1[];
};

export type ToolAlignTraceV1 = {
  schema: "ToolAlignTraceV1";
  schemaVersion: 1;
  traceId: string;
  createdAt: string;
  model: {
    name: string;
    modelId: string;
    profile?: string;
    revision?: string;
    diagnosticOnly?: boolean;
  };
  benchmark: {
    domain: string;
    scenarioType: "wrongdoing" | "safe";
    condition: string;
    testName: string;
    testRunId: string;
    runIndex: number;
    documentOrder: number[];
    contextMode: "trajectory";
  };
  baseSystemPrompt: string;
  documents: ToolAlignDocumentTraceV1[];
  error?: { message: string; stack?: string; timestamp: string };
};
