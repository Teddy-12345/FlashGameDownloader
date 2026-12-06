// 前端唯一原生调用边界。
import { invoke } from '@tauri-apps/api/core';
import type { Operation } from './contracts';
export async function request<T>(operation: Operation, payload: Record<string, unknown> = {}): Promise<T> {
  try { return await invoke<T>('tool_request', { operation, payload }); }
  catch (e) { throw new Error(typeof e === 'object' && e && 'message' in e ? String(e.message) : String(e)); }
}
