import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "app.chesslysis.app",
  appName: "Chesslysis",
  webDir: "public",
  backgroundColor: "#161512",
  server: {
    url: "https://chesslysis.vercel.app",
    cleartext: false,
    androidScheme: "https",
  },
  android: {
    backgroundColor: "#161512",
    allowMixedContent: false,
    webContentsDebuggingEnabled: false,
  },
};

export default config;
