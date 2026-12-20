"use strict";
Object.defineProperty(exports, "__esModule", { value: true });

// 坑：registerToolboxUiModule 的 screen 必须是「可序列化的字符串路径」，
// 传 require("./ui/index.ui.js").default 会报
//   registerToolPkgToolboxUiModule requires a serializable screen reference
// （supermode 就是以 require 形式传、一直失败；deepseek_breaker 传字符串路径才成功）
function registerToolPkg() {
    try {
        ToolPkg.registerToolboxUiModule({
            id: "ai_pdf_panel_ui",
            runtime: "compose_dsl",
            screen: "dist/ui/index.ui.js",
            params: {},
            title: { zh: "PDF 排版面板", en: "PDF Presets Panel" },
            keepAlive: true
        });
        console.log("[ai_pdf_panel] toolboxUi ok");
    } catch (e) {
        console.log("[ai_pdf_panel] register failed: " + String(e));
    }
    return true;
}
exports.registerToolPkg = registerToolPkg;
