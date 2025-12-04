/**
 * AI-Kit API Client
 * Unified client for backend communication
 * 
 * Usage:
 *   import { api, chat, memories } from './api.js';
 *   
 *   // Chat completion
 *   const response = await chat.send({ messages, provider, model });
 *   
 *   // Streaming
 *   for await (const chunk of chat.stream({ messages, provider, model })) {
 *     console.log(chunk);
 *   }
 *   
 *   // Memories
 *   const all = await memories.list();
 *   const created = await memories.create({ content, metadata });
 */

const API_BASE = window.API_BASE || 'http://localhost:8000';

// =============================================================================
// CORE API
// =============================================================================

class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

async function request(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`;
  
  const config = {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  };

  if (config.body && typeof config.body === 'object') {
    config.body = JSON.stringify(config.body);
  }

  const response = await fetch(url, config);

  if (!response.ok) {
    let errorData;
    try {
      errorData = await response.json();
    } catch {
      errorData = await response.text();
    }
    throw new ApiError(
      errorData?.detail || errorData || 'Request failed',
      response.status,
      errorData
    );
  }

  // Handle empty responses
  const text = await response.text();
  return text ? JSON.parse(text) : null;
}

// =============================================================================
// CHAT API
// =============================================================================

export const chat = {
  /**
   * Send a chat completion request
   */
  async send({ provider, model, messages, apiKey, system, maxTokens, temperature }) {
    return request('/v1/chat', {
      method: 'POST',
      body: {
        provider,
        model,
        messages,
        api_key: apiKey,
        system,
        max_tokens: maxTokens,
        temperature,
      },
    });
  },

  /**
   * Stream a chat completion
   * @yields {string} Content chunks
   */
  async *stream({ provider, model, messages, apiKey, system, maxTokens, temperature }) {
    const response = await fetch(`${API_BASE}/v1/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        provider,
        model,
        messages,
        api_key: apiKey,
        system,
        max_tokens: maxTokens,
        temperature,
      }),
    });

    if (!response.ok) {
      const error = await response.text();
      throw new ApiError(error, response.status);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value);
      const lines = chunk.split('\n');

      for (const line of lines) {
        if (line.startsWith('data: ') && line !== 'data: [DONE]') {
          try {
            const data = JSON.parse(line.slice(6));
            if (data.content) {
              yield data.content;
            }
          } catch {
            // Skip malformed JSON
          }
        }
      }
    }
  },

  /**
   * Get available models
   */
  async models() {
    return request('/v1/models');
  },
};

// =============================================================================
// MEMORIES API
// =============================================================================

export const memories = {
  /**
   * List all memories
   */
  async list({ limit = 50, offset = 0, search } = {}) {
    const params = new URLSearchParams();
    if (limit) params.set('limit', limit);
    if (offset) params.set('offset', offset);
    if (search) params.set('search', search);
    
    return request(`/v1/memories?${params}`);
  },

  /**
   * Get a single memory
   */
  async get(id) {
    return request(`/v1/memories/${id}`);
  },

  /**
   * Create a new memory
   */
  async create({ content, metadata = {} }) {
    return request('/v1/memories', {
      method: 'POST',
      body: { content, metadata },
    });
  },

  /**
   * Update a memory
   */
  async update(id, { content, metadata }) {
    return request(`/v1/memories/${id}`, {
      method: 'PUT',
      body: { content, metadata },
    });
  },

  /**
   * Delete a memory
   */
  async delete(id) {
    return request(`/v1/memories/${id}`, {
      method: 'DELETE',
    });
  },

  /**
   * Search memories semantically
   */
  async search(query, { limit = 10 } = {}) {
    return request('/v1/memories/search', {
      method: 'POST',
      body: { query, limit },
    });
  },
};

// =============================================================================
// DOCUMENTS API
// =============================================================================

export const documents = {
  /**
   * List all documents
   */
  async list({ limit = 50, offset = 0 } = {}) {
    const params = new URLSearchParams();
    if (limit) params.set('limit', limit);
    if (offset) params.set('offset', offset);
    
    return request(`/v1/documents?${params}`);
  },

  /**
   * Get a single document
   */
  async get(id) {
    return request(`/v1/documents/${id}`);
  },

  /**
   * Create a new document
   */
  async create({ title, content }) {
    return request('/v1/documents', {
      method: 'POST',
      body: { title, content },
    });
  },

  /**
   * Update a document
   */
  async update(id, { title, content }) {
    return request(`/v1/documents/${id}`, {
      method: 'PUT',
      body: { title, content },
    });
  },

  /**
   * Delete a document
   */
  async delete(id) {
    return request(`/v1/documents/${id}`, {
      method: 'DELETE',
    });
  },
};

// =============================================================================
// CONVERSATIONS API
// =============================================================================

export const conversations = {
  /**
   * List all conversations
   */
  async list({ limit = 50, offset = 0 } = {}) {
    const params = new URLSearchParams();
    if (limit) params.set('limit', limit);
    if (offset) params.set('offset', offset);
    
    return request(`/v1/conversations?${params}`);
  },

  /**
   * Get a single conversation with messages
   */
  async get(id) {
    return request(`/v1/conversations/${id}`);
  },

  /**
   * Create a new conversation
   */
  async create({ title, provider, model }) {
    return request('/v1/conversations', {
      method: 'POST',
      body: { title, provider, model },
    });
  },

  /**
   * Add a message to a conversation
   */
  async addMessage(conversationId, { role, content }) {
    return request(`/v1/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: { role, content },
    });
  },

  /**
   * Delete a conversation
   */
  async delete(id) {
    return request(`/v1/conversations/${id}`, {
      method: 'DELETE',
    });
  },
};

// =============================================================================
// EXPORT API
// =============================================================================

export const exportData = {
  /**
   * Export all data as JSON
   */
  async json() {
    return request('/v1/export/json');
  },

  /**
   * Export a conversation as Markdown
   */
  async markdown(conversationId) {
    const response = await fetch(`${API_BASE}/v1/export/markdown/${conversationId}`);
    return response.text();
  },
};

// =============================================================================
// HEALTH CHECK
// =============================================================================

export async function healthCheck() {
  try {
    const response = await request('/');
    return { ok: true, data: response };
  } catch (error) {
    return { ok: false, error: error.message };
  }
}

// =============================================================================
// DEFAULT EXPORT
// =============================================================================

export const api = {
  chat,
  memories,
  documents,
  conversations,
  export: exportData,
  healthCheck,
  ApiError,
};

export default api;
