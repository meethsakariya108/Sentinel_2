import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.sentinelpay.app',
  appName: 'Sentinel Pay',
  webDir: 'dist/frontend/browser',
  plugins: {
    CapacitorHttp: {
      enabled: true
    }
  }
};

export default config;
