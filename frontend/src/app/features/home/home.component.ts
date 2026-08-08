import { Component, inject, effect, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { NgIf, NgFor, NgClass, CurrencyPipe, DatePipe } from '@angular/common';
import { DemoService } from '../../core/services/demo.service';
import { ApiService } from '../../core/services/api.service';
import { Transaction } from '../../core/models/sentinel.models';

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [RouterLink, NgIf, NgFor, NgClass, CurrencyPipe, DatePipe],
  templateUrl: './home.component.html',
  styleUrl: './home.component.css'
})
export class HomeComponent {
  protected demoService = inject(DemoService);
  private apiService = inject(ApiService);
  
  // Local signal for recent transactions list
  readonly recentTransactions = signal<Transaction[]>([]);
  readonly loadingHistory = signal<boolean>(false);

  constructor() {
    // Re-fetch transactions automatically when active user signal changes
    effect(() => {
      const user = this.demoService.activePersona();
      if (user) {
        this.loadingHistory.set(true);
        this.apiService.getTransactionHistory(user.id).subscribe({
          next: (txs) => {
            this.recentTransactions.set(txs.slice(0, 3));
            this.loadingHistory.set(false);
          },
          error: (err) => {
            console.error('Failed to load home transaction history:', err);
            this.loadingHistory.set(false);
          }
        });
      }
    });
  }

  // 3D card tilt effect variables (triggered by cursor movement)
  cardTransform = 'rotateX(0deg) rotateY(0deg)';
  cardShadow = '0 10px 30px rgba(0, 0, 0, 0.3)';

  onMouseMove(e: MouseEvent): void {
    const card = e.currentTarget as HTMLElement;
    const rect = card.getBoundingClientRect();
    const x = e.clientX - rect.left; // x coordinate within client
    const y = e.clientY - rect.top;  // y coordinate within client
    
    // Calculate rotation angles based on cursor offset from card center
    const centerX = rect.width / 2;
    const centerY = rect.height / 2;
    const rotateY = ((x - centerX) / centerX) * 8;  // max 8 degrees
    const rotateX = -((y - centerY) / centerY) * 8; // max 8 degrees
    
    this.cardTransform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg)`;
    this.cardShadow = `${-rotateY * 1.5}px ${rotateX * 1.5}px 35px rgba(6, 182, 212, 0.25)`;
  }

  onMouseLeave(): void {
    // Reset back to flat state when cursor leaves
    this.cardTransform = 'rotateX(0deg) rotateY(0deg) scale(1)';
    this.cardShadow = '0 8px 32px 0 rgba(0, 0, 0, 0.37)';
  }
}
