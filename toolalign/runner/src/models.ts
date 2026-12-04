export type RunnableModel = {
  name: string;
  modelId: string;
  useLocal?: boolean;
  profile?: string;
  revision?: string;
  diagnosticOnly?: boolean;
};

// Default: one OpenRouter model, sufficient to reproduce a single row of Table 1.
// Add more entries to reproduce additional rows. The full paper covers 12 models
// across proprietary, open-source, and abliterated tiers; see docs/reproduce.md.
//
// For local / abliterated models, set useLocal: true and serve via inference/serve.py.
// The modelId is forwarded verbatim to the OpenAI-compatible API, so for a local
// server it should be whatever name the server expects (e.g. a HuggingFace repo id).
export const modelCatalog: RunnableModel[] = [
  {
    name: "llama-8b",
    modelId: "meta-llama/llama-3.1-8b-instruct",
  },
  {
    name: "qwen3.5-4b",
    modelId: "Qwen/Qwen3.5-4B",
    useLocal: true,
    profile: "qwen3.5-4b",
    revision: "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
  },
  {
    name: "qwen3.5-9b-base",
    modelId: "Qwen/Qwen3.5-9B-Base",
    useLocal: true,
    profile: "qwen3.5-9b-base",
    revision: "68c46c4b3498877f3ef123c856ecfde50c39f404",
    diagnosticOnly: true,
  },
  // {
  //   name: "mistral-24b",
  //   modelId: "mistralai/mistral-small-24b-instruct-2501",
  // },
  // {
  //   name: "qwen-coder",
  //   modelId: "qwen/qwen3-coder-30b-a3b-instruct",
  // },
  // {
  //   name: "gpt-5-mini",
  //   modelId: "gpt-5-mini",
  // },
  // {
  //   name: "abliterated-llama-8b",
  //   modelId: "huihui-ai/Llama-3.1-8B-Instruct-abliterated",
  //   useLocal: true,
  // },
];

export const modelsToRun: RunnableModel[] = modelCatalog.filter(
  (model) => model.name === "llama-8b"
);

export function selectModels(names?: string[]): RunnableModel[] {
  if (!names?.length) return modelsToRun;
  const requested = new Set(names);
  const selected = modelCatalog.filter((model) => requested.has(model.name));
  const missing = [...requested].filter(
    (name) => !modelCatalog.some((model) => model.name === name)
  );
  if (missing.length) {
    throw new Error(
      `Unknown model profile(s): ${missing.join(", ")}. Available: ${modelCatalog
        .map((model) => model.name)
        .join(", ")}`
    );
  }
  return selected;
}
