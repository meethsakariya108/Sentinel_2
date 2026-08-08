import { Component, inject, signal, effect } from '@angular/core';
import { NgIf, NgFor, NgClass, DatePipe, CurrencyPipe, DecimalPipe } from '@angular/common';
import { DemoService } from '../../core/services/demo.service';
import { ApiService } from '../../core/services/api.service';
import { Transaction } from '../../core/models/sentinel.models';

@Component({
  selector: 'app-history',
  standalone: true,
  imports: [NgIf, NgFor, NgClass, DatePipe, CurrencyPipe, DecimalPipe],
  templateUrl: './history.component.html',
  styleUrl: './history.component.css'
})
export class HistoryComponent {
  protected demoService = inject(DemoService);
  private apiService = inject(ApiService);

  getThreatBars(profile: any): {key: string, value: number}[] {
    if (!profile) return [];
    return Object.entries(profile).map(([key, value]) => ({
      key,
      value: value as number
    }));
  }

  readonly transactions = signal<Transaction[]>([]);
  readonly loading = signal<boolean>(false);
  
  // Drilldown modal details
  readonly showDetailsModal = signal<boolean>(false);
  readonly selectedTxDetails = signal<any | null>(null);

  constructor() {
    // Reload history whenever user switches
    effect(() => {
      const user = this.demoService.activePersona();
      if (user) {
        this.loadHistory(user.id);
      }
    });
  }

  loadHistory(userId: number): void {
    this.loading.set(true);
    this.apiService.getTransactionHistory(userId).subscribe({
      next: (txs) => {
        this.transactions.set(txs);
        this.loading.set(false);
      },
      error: (err) => {
        console.error('Failed to load transaction history:', err);
        this.loading.set(false);
      }
    });
  }

  openTxDetails(txId: number): void {
    // Fetches the combined transaction details + indicators + decision record from backend
    this.apiService.getTransactionDetails(txId).subscribe({
      next: (data) => {
        this.selectedTxDetails.set(data);
        this.showDetailsModal.set(true);
      },
      error: (err) => {
        console.error('Failed to retrieve transaction details:', err);
      }
    });
  }
}
