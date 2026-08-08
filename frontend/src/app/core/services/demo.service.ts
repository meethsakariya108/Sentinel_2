import { Injectable, signal, computed } from '@angular/core';
import { ApiService } from './api.service';
import { User, DemoPersona } from '../models/sentinel.models';
import { forkJoin, tap } from 'rxjs';

@Injectable({
  providedIn: 'root'
})
export class DemoService {
  // Active state signals
  readonly activePersona = signal<User | null>(null);
  readonly activePersonaType = signal<'PRIYA' | 'RAVI' | 'LAKSHMI'>('PRIYA');
  readonly personasMap = signal<{ [key: string]: DemoPersona }>({});
  
  // Computed helpers
  readonly activePersonaName = computed(() => this.activePersona()?.name || 'Guest');
  readonly activePersonaBalance = computed(() => this.activePersona()?.balance ?? 0.0);
  readonly activePersonaUpi = computed(() => this.activePersona()?.upi_id || '');
  readonly activePersonaDescription = computed(() => {
    const type = this.activePersonaType();
    return this.personasMap()[type]?.description || '';
  });
  
  constructor(private apiService: ApiService) {
    // Initial bootstrap
    this.initDemo();
  }

  initDemo(): void {
    // Fetch personas metadata and load initial Priya persona
    forkJoin({
      personas: this.apiService.getDemoPersonas(),
      users: this.apiService.getUsers()
    }).subscribe({
      next: ({ personas, users }) => {
        this.personasMap.set(personas);
        // Find Priya in users list
        const priyaUser = users.find(u => u.persona === 'PRIYA');
        if (priyaUser) {
          this.activePersona.set(priyaUser);
          this.activePersonaType.set('PRIYA');
        }
      },
      error: (err) => console.error('Failed to initialize demo service:', err)
    });
  }

  /**
   * Activates a demo persona by:
   * 1. Triggering the backend database reset/parameter script.
   * 2. Reloading the user profile and balances.
   */
  switchPersona(type: 'PRIYA' | 'RAVI' | 'LAKSHMI'): Observable<any> {
    this.activePersonaType.set(type);
    
    return this.apiService.activateDemoPersona(type).pipe(
      tap(() => {
        // Reload all users to get fresh balances from the seeded reset
        this.apiService.getUsers().subscribe({
          next: (users) => {
            const freshUser = users.find(u => u.persona === type);
            if (freshUser) {
              this.activePersona.set(freshUser);
            }
          },
          error: (err) => console.error('Error reloading users after switch:', err)
        });
      })
    );
  }

  /**
   * Refreshes the active persona balance (e.g., after a payment completes).
   */
  refreshBalance(): void {
    const current = this.activePersona();
    if (!current) return;
    
    this.apiService.getUser(current.id).subscribe({
      next: (user) => {
        this.activePersona.set(user);
      },
      error: (err) => console.error('Failed to refresh user balance:', err)
    });
  }
}

// Simple helper type to import Observable
import { Observable } from 'rxjs';
