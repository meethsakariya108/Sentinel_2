import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { User, Payee, Transaction, PreparePaymentResponse, DemoPersona } from '../models/sentinel.models';

@Injectable({
  providedIn: 'root'
})
export class ApiService {
  // TODO: Set this to your PC's actual local IPv4 address (run 'ipconfig' in command prompt)
  private readonly PC_IP = '10.36.249.226';

  private baseUrl = (window as any).Capacitor !== undefined
    ? `http://${this.PC_IP}:8000/api`
    : (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
        ? 'http://localhost:8000/api'
        : `http://${window.location.hostname}:8000/api`);

  constructor(private http: HttpClient) {}

  // --- Users ---
  getUsers(): Observable<User[]> {
    return this.http.get<User[]>(`${this.baseUrl}/users`);
  }

  getUser(userId: number): Observable<User> {
    return this.http.get<User>(`${this.baseUrl}/users/${userId}`);
  }

  getUserPayees(userId: number): Observable<Payee[]> {
    return this.http.get<Payee[]>(`${this.baseUrl}/users/${userId}/payees`);
  }

  // --- Payments ---
  preparePayment(payload: any): Observable<PreparePaymentResponse> {
    return this.http.post<PreparePaymentResponse>(`${this.baseUrl}/payments/prepare`, payload);
  }

  executePayment(payload: {
    transaction_id: number;
    auth_factor: string;
    auth_success: boolean;
    failure_reason?: string;
  }): Observable<any> {
    return this.http.post<any>(`${this.baseUrl}/payments/execute`, payload);
  }

  getTransactionDetails(txId: number): Observable<any> {
    return this.http.get<any>(`${this.baseUrl}/payments/${txId}`);
  }

  getTransactionHistory(userId: number): Observable<Transaction[]> {
    return this.http.get<Transaction[]>(`${this.baseUrl}/payments/history/${userId}`);
  }

  // --- Security ---
  getSecurityHistory(userId: number): Observable<any[]> {
    return this.http.get<any[]>(`${this.baseUrl}/security/history/${userId}`);
  }

  getSecurityDecision(txId: number): Observable<any> {
    return this.http.get<any>(`${this.baseUrl}/security/decision/${txId}`);
  }

  // --- Verification Factors ---
  verifyPin(userId: number, pin: string): Observable<{ success: boolean }> {
    return this.http.post<{ success: boolean }>(`${this.baseUrl}/auth/pin/verify`, { user_id: userId, pin });
  }

  setupTotp(userId: number): Observable<{ secret: string; provisioning_uri: string }> {
    return this.http.get<{ secret: string; provisioning_uri: string }>(`${this.baseUrl}/auth/totp/setup/${userId}`);
  }

  enableTotp(userId: number, token: string): Observable<{ success: boolean }> {
    return this.http.post<{ success: boolean }>(`${this.baseUrl}/auth/totp/enable`, { user_id: userId, token });
  }

  verifyTotp(userId: number, token: string): Observable<{ success: boolean }> {
    return this.http.post<{ success: boolean }>(`${this.baseUrl}/auth/totp/verify`, { user_id: userId, token });
  }

  getOobStatus(txId: number): Observable<{ id: number; challenge: string; status: string }> {
    return this.http.get<{ id: number; challenge: string; status: string }>(`${this.baseUrl}/auth/oob/status/${txId}`);
  }

  getPendingOob(userId: number): Observable<any[]> {
    return this.http.get<any[]>(`${this.baseUrl}/auth/oob/pending/${userId}`);
  }

  approveOob(challengeId: number): Observable<{ success: boolean }> {
    return this.http.post<{ success: boolean }>(`${this.baseUrl}/auth/oob/approve`, { challenge_id: challengeId });
  }

  rejectOob(challengeId: number): Observable<{ success: boolean }> {
    return this.http.post<{ success: boolean }>(`${this.baseUrl}/auth/oob/reject`, { challenge_id: challengeId });
  }

  // --- WebAuthn / Passkeys ---
  getPasskeyRegisterOptions(userId: number): Observable<any> {
    return this.http.get<any>(`${this.baseUrl}/auth/passkey/register/options/${userId}`);
  }

  verifyPasskeyRegistration(userId: number, responseData: any): Observable<{ success: boolean }> {
    return this.http.post<{ success: boolean }>(`${this.baseUrl}/auth/passkey/register/verify/${userId}`, responseData);
  }

  getPasskeyAuthOptions(userId: number): Observable<any> {
    return this.http.get<any>(`${this.baseUrl}/auth/passkey/authenticate/options/${userId}`);
  }

  verifyPasskeyAuth(userId: number, responseData: any): Observable<{ success: boolean }> {
    return this.http.post<{ success: boolean }>(`${this.baseUrl}/auth/passkey/authenticate/verify/${userId}`, responseData);
  }

  // --- Demo ---
  getDemoPersonas(): Observable<{ [key: string]: DemoPersona }> {
    return this.http.get<{ [key: string]: DemoPersona }>(`${this.baseUrl}/demo/personas`);
  }

  activateDemoPersona(persona: string): Observable<any> {
    return this.http.post<any>(`${this.baseUrl}/demo/personas/${persona}/activate`, {});
  }

  getHealth(): Observable<any> {
    return this.http.get<any>(`${this.baseUrl}/health`);
  }
}
