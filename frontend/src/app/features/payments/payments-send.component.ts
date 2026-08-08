import { Component, inject, signal, computed, effect } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { NgIf, NgFor, NgClass, CurrencyPipe, DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { DemoService } from '../../core/services/demo.service';
import { ApiService } from '../../core/services/api.service';
import { FingerprintService } from '../../core/services/fingerprint.service';
import { Payee, User, PreparePaymentResponse, SecurityDecisionRecord } from '../../core/models/sentinel.models';
import { 
  preProcessAuthenticationOptions, 
  postProcessAuthenticationResponse 
} from '../../core/utils/webauthn-helper';
import { Subscription, interval } from 'rxjs';
import { takeWhile } from 'rxjs/operators';

@Component({
  selector: 'app-payments-send',
  standalone: true,
  imports: [NgIf, NgFor, NgClass, CurrencyPipe, DecimalPipe, FormsModule, RouterLink],
  templateUrl: './payments-send.component.html',
  styleUrl: './payments-send.component.css'
})
export class PaymentsSendComponent {
  protected demoService = inject(DemoService);
  private apiService = inject(ApiService);
  private fingerprintService = inject(FingerprintService);
  private router = inject(Router);

  // Flow steps: 'RECIPIENT' | 'AMOUNT' | 'REVIEW' | 'SECURING' | 'AUTH' | 'SUCCESS' | 'BLOCKED'
  readonly currentStep = signal<'RECIPIENT' | 'AMOUNT' | 'REVIEW' | 'SECURING' | 'AUTH' | 'SUCCESS' | 'BLOCKED'>('RECIPIENT');
  readonly parseFloat = parseFloat;

  getThreatBars(profile: any): {key: string, value: number}[] {
    if (!profile) return [];
    return Object.entries(profile).map(([key, value]) => ({
      key,
      value: value as number
    }));
  }
  
  // Data state
  readonly payees = signal<Payee[]>([]);
  readonly selectedPayee = signal<Payee | null>(null);
  readonly inputAmount = signal<string>('');
  readonly paymentMemo = signal<string>('');
  readonly searchingPayee = signal<string>('');
  
  // API responses
  readonly preparedResponse = signal<PreparePaymentResponse | null>(null);
  readonly authError = signal<string | null>(null);
  readonly executing = signal<boolean>(false);
  
  // Security transition animations
  readonly securingPhase = signal<string>('Analyzing indicators...');
  
  // Inputs fields for verifications
  totpToken = '';
  pinCode = '';
  pinFocusedIndex = 0;
  
  // Explanations Accordion
  readonly showWhyFactor = signal<boolean>(false);
  
  // OOB challenges state
  oobCountdown = 120; // 2 minutes
  oobTimerSub?: Subscription;
  oobPollSub?: Subscription;
  
  // Computed payee filter
  readonly filteredPayees = computed(() => {
    const q = this.searchingPayee().toLowerCase().trim();
    if (!q) return this.payees();
    return this.payees().filter(p => 
      p.name.toLowerCase().includes(q) || 
      p.upi_id.toLowerCase().includes(q) || 
      p.phone.includes(q)
    );
  });
  
  private lastUserId: number | null = null;

  constructor() {
    // Load payees for the active persona
    effect(() => {
      const user = this.demoService.activePersona();
      if (user) {
        if (user.id !== this.lastUserId) {
          this.lastUserId = user.id;

          this.apiService.getUserPayees(user.id).subscribe(p => {
            this.payees.set(p);
          });
          
          // Auto-fill amount based on seed scenario to make it easy for judges
          const details = this.demoService.personasMap()[this.demoService.activePersonaType()];
          if (details) {
            this.inputAmount.set(details.target_amount.toString());
            // Set target payee
            this.apiService.getUserPayees(user.id).subscribe(pList => {
              const targetPayee = pList.find(p => p.upi_id === details.payee_upi);
              if (targetPayee) {
                this.selectedPayee.set(targetPayee);
              }
            });
          }
        }
      }
    });
  }

  // --- STEP TRANSITIONS ---
  selectPayee(payee: Payee): void {
    this.selectedPayee.set(payee);
    this.currentStep.set('AMOUNT');
  }

  confirmAmount(): void {
    const amt = parseFloat(this.inputAmount());
    if (isNaN(amt) || amt <= 0) {
      alert('Please enter a valid amount');
      return;
    }
    const balance = this.demoService.activePersonaBalance();
    if (amt > balance) {
      alert('Insufficient available balance');
      return;
    }
    this.currentStep.set('REVIEW');
  }

  paySecurely(): void {
    this.currentStep.set('SECURING');
    
    // Animate phase names
    const phases = [
      { name: 'Analyzing transaction indicators...', delay: 0 },
      { name: 'Inferring threat profile...', delay: 350 },
      { name: 'Selecting safest independent factor...', delay: 750 }
    ];
    
    phases.forEach(phase => {
      setTimeout(() => {
        if (this.currentStep() === 'SECURING') {
          this.securingPhase.set(phase.name);
        }
      }, phase.delay);
    });

    // Collect fingerprint indicators + active persona seed indicators
    const deviceIndicators = this.fingerprintService.collectFingerprint();
    const personaType = this.demoService.activePersonaType();
    const personaDetails = this.demoService.personasMap()[personaType];
    
    // Merge standard fingerprint attributes with scenario custom parameters
    const mergedPayload = {
      sender_id: this.demoService.activePersona()!.id,
      payee_upi_id: this.selectedPayee()!.upi_id,
      amount: parseFloat(this.inputAmount()),
      ...deviceIndicators,
      ...personaDetails.indicators // Load seeded SIM change, Remote access, distance, velocity
    };
    
    // Backend API prepare call
    this.apiService.preparePayment(mergedPayload).subscribe({
      next: (res) => {
        // Enforce a controlled animation timing (minimum 1000ms)
        setTimeout(() => {
          this.preparedResponse.set(res);
          const decision = res.decision_record.decision;
          
          if (decision === 'BLOCK') {
            this.currentStep.set('BLOCKED');
            // Inform demo service that balance may have updated (it hasn't since blocked, but refreshes state)
            this.demoService.refreshBalance();
          } else {
            this.currentStep.set('AUTH');
            this.initializeAuthFlow(res);
          }
        }, 1100);
      },
      error: (err) => {
        console.error('Payment preparation failed:', err);
        alert(err.error?.detail || 'An error occurred during security selection');
        this.currentStep.set('REVIEW');
      }
    });
  }

  // --- AUTH SELECTION ACTIONS ---
  initializeAuthFlow(response: PreparePaymentResponse): void {
    this.authError.set(null);
    this.totpToken = '';
    this.pinCode = '';
    this.pinFocusedIndex = 0;
    
    const factor = response.decision_record.selected_factor;
    
    if (factor === 'oob') {
      // Start Out-of-band challenge verification and timer
      this.oobCountdown = 120;
      this.startOobCountdown();
      this.startOobPolling(response.transaction_id);
    } else if (factor === 'passkey') {
      // Automatically prompt passkey on startup if possible
      setTimeout(() => {
        this.verifyPasskey();
      }, 500);
    }
  }

  verifyPin(): void {
    if (this.pinCode.length < 6) return;
    this.executing.set(true);
    
    const txId = this.preparedResponse()!.transaction_id;
    const userId = this.demoService.activePersona()!.id;
    
    this.apiService.verifyPin(userId, this.pinCode).subscribe({
      next: (res) => {
        if (res.success) {
          this.executePayment(txId, 'pin', true);
        } else {
          this.authError.set('Incorrect 6-digit payment PIN');
          this.executing.set(false);
          this.pinCode = '';
          this.pinFocusedIndex = 0;
        }
      },
      error: () => {
        this.authError.set('Authentication failed. Please try again.');
        this.executing.set(false);
      }
    });
  }

  verifyTotp(): void {
    if (this.totpToken.length < 6) return;
    this.executing.set(true);
    
    const txId = this.preparedResponse()!.transaction_id;
    const userId = this.demoService.activePersona()!.id;
    
    this.apiService.verifyTotp(userId, this.totpToken).subscribe({
      next: (res) => {
        if (res.success) {
          this.executePayment(txId, 'totp', true);
        } else {
          this.authError.set('Invalid Google Authenticator code');
          this.executing.set(false);
          this.totpToken = '';
        }
      },
      error: () => {
        this.authError.set('TOTP verification failed');
        this.executing.set(false);
      }
    });
  }

  async verifyPasskey(): Promise<void> {
    this.executing.set(true);
    this.authError.set(null);
    
    const txId = this.preparedResponse()!.transaction_id;
    const userId = this.demoService.activePersona()!.id;
    
    this.apiService.getPasskeyAuthOptions(userId).subscribe({
      next: async (options) => {
        // Check if browser supports WebAuthn
        if (!window.PublicKeyCredential) {
          this.executing.set(false);
          this.authError.set('WebAuthn/Passkey not supported by browser. Using DEMO fallback option below.');
          return;
        }
        
        try {
          const processedOptions = preProcessAuthenticationOptions(options);
          const assertion = await navigator.credentials.get({ publicKey: processedOptions });
          const responseData = postProcessAuthenticationResponse(assertion);
          
          this.apiService.verifyPasskeyAuth(userId, responseData).subscribe({
            next: (res) => {
              if (res.success) {
                this.executePayment(txId, 'passkey', true);
              } else {
                this.authError.set('Passkey verification failed on backend');
                this.executing.set(false);
              }
            },
            error: () => {
              this.authError.set('Passkey signature validation error');
              this.executing.set(false);
            }
          });
        } catch (err: any) {
          console.warn('Native WebAuthn cancelled or failed. Emitting fallback choice:', err);
          this.authError.set(`WebAuthn Error: ${err.message || err}. Click below to simulate.`);
          this.executing.set(false);
        }
      },
      error: (err) => {
        this.authError.set('Failed to fetch passkey challenge');
        this.executing.set(false);
      }
    });
  }

  simulatePasskeyFallback(): void {
    this.executing.set(true);
    const txId = this.preparedResponse()!.transaction_id;
    const userId = this.demoService.activePersona()!.id;
    
    // Send simulated response parameters
    this.apiService.verifyPasskeyAuth(userId, { demo_fallback: true }).subscribe({
      next: (res) => {
        if (res.success) {
          this.executePayment(txId, 'passkey', true);
        } else {
          this.authError.set('Simulated passkey verification failed');
          this.executing.set(false);
        }
      },
      error: () => {
        this.authError.set('Connection error on simulation');
        this.executing.set(false);
      }
    });
  }

  // --- OUT OF BAND (OOB) SIMULATION POLLING ---
  startOobCountdown(): void {
    this.stopOobTimer();
    this.oobTimerSub = interval(1000).subscribe(() => {
      if (this.oobCountdown > 0) {
        this.oobCountdown--;
      } else {
        this.stopOobTimer();
        this.authError.set('Out-of-band request expired.');
      }
    });
  }

  startOobPolling(txId: number): void {
    this.stopOobPolling();
    this.oobPollSub = interval(2000).pipe(
      takeWhile(() => this.currentStep() === 'AUTH' && this.oobCountdown > 0)
    ).subscribe(() => {
      this.apiService.getOobStatus(txId).subscribe(res => {
        if (res.status === 'APPROVED') {
          this.stopOobPolling();
          this.stopOobTimer();
          this.executePayment(txId, 'oob', true);
        } else if (res.status === 'REJECTED') {
          this.stopOobPolling();
          this.stopOobTimer();
          this.executePayment(txId, 'oob', false, 'Verification request rejected by user on trusted device');
        }
      });
    });
  }

  simulateOobApproval(): void {
    const challenge = this.preparedResponse()?.oob_challenge;
    if (!challenge) return;
    
    // Simulate user approving challenge via the trusted device panel
    // Fetch pending challenges for user, then approve the latest one
    const userId = this.demoService.activePersona()!.id;
    this.apiService.getPendingOob(userId).subscribe(list => {
      const currentCh = list.find(c => c.transaction_id === this.preparedResponse()!.transaction_id);
      if (currentCh) {
        this.apiService.approveOob(currentCh.id).subscribe();
      }
    });
  }

  stopOobTimer(): void {
    if (this.oobTimerSub) {
      this.oobTimerSub.unsubscribe();
      this.oobTimerSub = undefined;
    }
  }

  stopOobPolling(): void {
    if (this.oobPollSub) {
      this.oobPollSub.unsubscribe();
      this.oobPollSub = undefined;
    }
  }

  // --- LEDGER EXECUTION ---
  executePayment(txId: number, factor: string, success: boolean, reason?: string): void {
    this.executing.set(true);
    
    this.apiService.executePayment({
      transaction_id: txId,
      auth_factor: factor,
      auth_success: success,
      failure_reason: reason
    }).subscribe({
      next: (res) => {
        this.executing.set(false);
        this.demoService.refreshBalance(); // Update dashboard balance signal
        if (res.status === 'SUCCESS') {
          this.currentStep.set('SUCCESS');
        } else {
          this.currentStep.set('BLOCKED');
        }
      },
      error: (err) => {
        this.executing.set(false);
        this.authError.set(err.error?.detail || 'Ledger transaction failed to commit');
        this.currentStep.set('BLOCKED');
      }
    });
  }

  // --- PIN FIELD HELPER INPUTS ---
  onPinInput(e: Event): void {
    const val = (e.target as HTMLInputElement).value;
    // Filter digits
    this.pinCode = val.replace(/[^0-9]/g, '').slice(0, 6);
    this.pinFocusedIndex = this.pinCode.length;
    
    if (this.pinCode.length === 6) {
      this.verifyPin();
    }
  }

  resetForm(): void {
    this.stopOobTimer();
    this.stopOobPolling();
    this.selectedPayee.set(null);
    this.inputAmount.set('');
    this.paymentMemo.set('');
    this.preparedResponse.set(null);
    this.authError.set(null);
    this.currentStep.set('RECIPIENT');
  }

  ngOnDestroy(): void {
    this.stopOobTimer();
    this.stopOobPolling();
  }
}
