import { Injectable } from '@angular/core';
import { SecurityIndicators } from '../models/sentinel.models';

@Injectable({
  providedIn: 'root'
})
export class FingerprintService {
  
  /**
   * Manually collects browser and device attributes to generate a lightweight
   * device fingerprint indicator.
   */
  collectFingerprint(): SecurityIndicators {
    const ua = navigator.userAgent;
    const width = window.screen.width;
    const height = window.screen.height;
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
    const concurrency = navigator.hardwareConcurrency || 4;
    const language = navigator.language || 'en-US';
    const platform = (navigator as any).userAgentData?.platform || navigator.platform || 'unknown';
    
    // Generate lightweight canvas hash
    const canvasHash = this.getCanvasHash();
    
    // Build combined raw string
    const rawFingerprint = `${ua}|${width}x${height}|${timezone}|${concurrency}|${language}|${platform}|${canvasHash}`;
    const hash = this.djb2Hash(rawFingerprint);
    
    return {
      fingerprint_hash: hash,
      user_agent: ua,
      screen_width: width,
      screen_height: height,
      timezone: timezone,
      hardware_concurrency: concurrency
    };
  }

  private getCanvasHash(): string {
    try {
      const canvas = document.createElement('canvas');
      canvas.width = 200;
      canvas.height = 30;
      const ctx = canvas.getContext('2d');
      if (!ctx) return 'no-canvas-context';
      
      ctx.textBaseline = 'top';
      ctx.font = "14px 'Arial', sans-serif";
      ctx.fillStyle = '#06b6d4'; // Cyan accent
      ctx.fillRect(10, 5, 50, 20);
      ctx.fillStyle = '#2563eb'; // Blue primary
      ctx.fillText('SentinelPay 🛡 Prototype', 5, 8);
      
      return canvas.toDataURL();
    } catch (e) {
      return 'canvas-blocked';
    }
  }

  private djb2Hash(str: string): string {
    let hash = 5381;
    for (let i = 0; i < str.length; i++) {
      hash = ((hash << 5) + hash) + str.charCodeAt(i);
    }
    // Return unsigned 32-bit hex string
    return (hash >>> 0).toString(16);
  }
}
