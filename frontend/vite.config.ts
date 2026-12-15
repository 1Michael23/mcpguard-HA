import { defineConfig } from "vite";

export default defineConfig({
  build: {
    outDir: "../custom_components/mcpguard/panel",
    emptyOutDir: false,
    copyPublicDir: false,
    sourcemap: false,
    minify: true,
    target: "es2022",
    lib: {
      entry: "src/mcpguard-panel.ts",
      formats: ["es"],
      fileName: () => "mcpguard-panel.js",
    },
    rollupOptions: {
      output: {
        inlineDynamicImports: true,
      },
    },
  },
});
