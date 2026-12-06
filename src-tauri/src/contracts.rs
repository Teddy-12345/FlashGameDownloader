// 与 src/api/contracts.ts 同步的工具操作与结构化错误。
use serde::{Deserialize, Serialize};
#[derive(Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Operation { List, Import, Save, Export, Image, Download, Media, Storage }
impl Operation {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::List => "list", Self::Import => "import", Self::Save => "save",
            Self::Export => "export", Self::Image => "image", Self::Download => "download", Self::Media => "media", Self::Storage => "storage",
        }
    }
}
#[derive(Serialize)]
pub struct ToolError { pub code: &'static str, pub message: String }
