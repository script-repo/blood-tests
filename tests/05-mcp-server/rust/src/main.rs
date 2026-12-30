use rmcp::{
    ErrorData as McpError, ServerHandler, ServiceExt,
    handler::server::{router::tool::ToolRouter, wrapper::Parameters},
    model::{CallToolResult, ContentBlock, Implementation, ServerCapabilities, ServerConfig},
    schemars, tool, tool_handler, tool_router,
    transport::stdio,
};
use serde::Deserialize;

#[derive(Deserialize, schemars::JsonSchema)]
struct AddArgs {
    a: i64,
    b: i64,
}

#[derive(Deserialize, schemars::JsonSchema)]
struct TextArgs {
    text: String,
}

#[derive(Clone)]
struct BenchServer {
    tool_router: ToolRouter<Self>,
}

#[tool_router]
impl BenchServer {
    fn new() -> Self {
        Self {
            tool_router: Self::tool_router(),
        }
    }

    #[tool(description = "Add two integers.")]
    fn add(&self, Parameters(AddArgs { a, b }): Parameters<AddArgs>) -> Result<CallToolResult, McpError> {
        Ok(CallToolResult::success(vec![ContentBlock::text((a + b).to_string())]))
    }

    #[tool(description = "Echo the input text.")]
    fn echo(&self, Parameters(TextArgs { text }): Parameters<TextArgs>) -> Result<CallToolResult, McpError> {
        Ok(CallToolResult::success(vec![ContentBlock::text(text)]))
    }

    #[tool(description = "Count whitespace-separated words.")]
    fn word_count(&self, Parameters(TextArgs { text }): Parameters<TextArgs>) -> Result<CallToolResult, McpError> {
        let count = text.split_whitespace().count();
        Ok(CallToolResult::success(vec![ContentBlock::text(count.to_string())]))
    }
}

#[tool_handler]
impl ServerHandler for BenchServer {
    fn get_info(&self) -> ServerConfig {
        let mut info = ServerConfig::default();
        info.server_info = Implementation::new("rust-mcp", "0.1.0");
        info.capabilities = ServerCapabilities::builder().enable_tools().build();
        info
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let service = BenchServer::new().serve(stdio()).await?;
    service.waiting().await?;
    Ok(())
}
