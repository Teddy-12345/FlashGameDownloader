// 前后端 JSON 协议：只暴露工具需要的固定操作。
export interface Game {
  id: string; title: string; description: string; genre: string;
  tags: string[]; notes: string; status: string; localVersion: string;
  logo: string | null; screenshots: string[]; sha256: string; bytes: number;
  logoDataUrl?: string | null;
}
export type Operation = 'list' | 'import' | 'download' | 'save' | 'export' | 'image' | 'media' | 'storage';
export interface ToolError { code: string; message: string }
