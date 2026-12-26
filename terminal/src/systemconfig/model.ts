import type { ModelOption } from "../dto/model";

export const WATSONX_MODEL_ID = 1;
export const DEEPSEEK_FLASH_MODEL_ID = 6;

export const MODEL_OPTIONS: ModelOption[] = [
  { id: WATSONX_MODEL_ID, label: "IBM Granite (watsonx.ai)" },
  { id: 2, label: "Groq GPT-OSS 120B" },
  { id: 3, label: "Claude Fable 5" },
  { id: 4, label: "Kimi K2.6" },
  { id: 5, label: "DeepSeek Chat" },
  { id: DEEPSEEK_FLASH_MODEL_ID, label: "DeepSeek Flash" },
  { id: 7, label: "OpenRouter Auto" },
];

export function apiKeyPlaceholder(model_id: number): string {
  return model_id === WATSONX_MODEL_ID ? "API key:project_id..." : "API key...";
}
