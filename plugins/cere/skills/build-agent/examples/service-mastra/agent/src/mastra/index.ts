import { createOpenAICompatible } from '@ai-sdk/openai-compatible'
import { Agent } from '@mastra/core/agent'
import { Mastra } from '@mastra/core/mastra'
import { createTool } from '@mastra/core/tools'
import { z } from 'zod'

const cere = createOpenAICompatible({
  name: 'cere',
  baseURL: process.env.OPENAI_BASE_URL!,   // https://inference-gateway.../openai/v1
  apiKey: process.env.OPENAI_API_KEY,      // "placeholder": the egress proxy adds the real key
})

const wordCount = createTool({
  id: 'word-count',
  description: 'Count the words in a text',
  inputSchema: z.object({ text: z.string() }),
  outputSchema: z.object({ words: z.number() }),
  execute: async ({ text }) => ({ words: text.split(/\s+/).filter(Boolean).length }),
})

const helper = new Agent({
  id: 'helper',
  name: 'Helper',
  instructions: 'Answer briefly. Use the word-count tool for any counting.',
  model: cere.chatModel(process.env.MODEL ?? 'glm-5.3'),
  tools: { wordCount },
})

export const mastra = new Mastra({
  agents: { helper },
  server: { host: '0.0.0.0', port: Number(process.env.PORT ?? 4111) },
})
