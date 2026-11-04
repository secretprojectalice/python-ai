// Bundled Monaco (no CDN). Imported only by the lazily loaded exercise page.
// Monaco >= 0.57 creates its own web workers in a bundler-friendly way, so no
// MonacoEnvironment.getWorker setup is needed.
import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";

loader.config({ monaco });
