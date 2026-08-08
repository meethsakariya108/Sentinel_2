import { Component, inject, signal, effect } from '@angular/core';
import { NgIf, NgClass, CurrencyPipe } from '@angular/common';
import { DemoService } from '../../core/services/demo.service';
import { ApiService } from '../../core/services/api.service';
import { DemoPersona } from '../../core/models/sentinel.models';

@Component({
  selector: 'app-profile',
  standalone: true,
  imports: [NgIf, NgClass, CurrencyPipe],
  templateUrl: './profile.component.html',
  styleUrl: './profile.component.css'
})
export class ProfileComponent {
  protected demoService = inject(DemoService);
  private apiService = inject(ApiService);

  readonly personas = signal<any[]>([]);
  readonly isSwitching = signal<boolean>(false);
  readonly statusMessage = signal<string>('');
  
  // Backend config details
  readonly dbType = signal<string>('Detecting...');
  readonly webauthnEnabled = signal<boolean>(false);
  readonly demoMode = signal<boolean>(false);

  constructor() {
    this.loadBackendStatus();
    
    // Convert personas map to list for display
    effect(() => {
      const map = this.demoService.personasMap();
      const list = Object.entries(map).map(([key, val]) => ({
        key,
        ...val
      }));
      this.personas.set(list);
    });
  }

  loadBackendStatus(): void {
    this.apiService.getHealth().subscribe({
      next: (res) => {
        this.dbType.set(res.database);
        this.webauthnEnabled.set(res.webauthn);
        this.demoMode.set(res.demo_mode);
      },
      error: () => {
        this.dbType.set('Offline / Error');
        this.webauthnEnabled.set(false);
        this.demoMode.set(false);
      }
    });
  }

  selectScenario(personaKey: string): void {
    this.isSwitching.set(true);
    this.statusMessage.set(`Resetting ecosystem & activating scenario: ${personaKey}...`);
    
    const key = personaKey.toUpperCase() as 'PRIYA' | 'RAVI' | 'LAKSHMI';
    
    this.demoService.switchPersona(key).subscribe({
      next: (res) => {
        this.isSwitching.set(false);
        this.statusMessage.set(`Scenario for ${res.details.name} loaded successfully.`);
        setTimeout(() => {
          this.statusMessage.set('');
        }, 3000);
      },
      error: (err) => {
        console.error('Failed to switch demo persona:', err);
        this.isSwitching.set(false);
        this.statusMessage.set('Reset failed. Please verify FastAPI backend is running.');
      }
    });
  }

  resetEnvironment(): void {
    const current = this.demoService.activePersonaType();
    this.selectScenario(current);
  }
}
