/**
 * Helper utilities for WebAuthn/Passkey registration and authentication.
 * Handles conversions between base64url-encoded strings (sent by FastAPI)
 * and Uint8Array buffers (required by the browser's credential API).
 */

export function base64urlToBytes(base64url: string): Uint8Array {
  // Replace url safe characters and pad
  let base64 = base64url.replace(/-/g, '+').replace(/_/g, '/');
  const pad = base64.length % 4;
  if (pad) {
    if (pad === 1) {
      throw new Error('Invalid base64url string');
    }
    base64 += new Array(5 - pad).join('=');
  }
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

export function bytesToBase64url(bytes: ArrayBuffer): string {
  const byteArray = new Uint8Array(bytes);
  let binary = '';
  for (let i = 0; i < byteArray.length; i++) {
    binary += String.fromCharCode(byteArray[i]);
  }
  const base64 = btoa(binary);
  return base64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=/g, '');
}

/**
 * Pre-processes credential options received from FastAPI, converting
 * challenge and user ID strings into Uint8Arrays.
 */
export function preProcessRegistrationOptions(options: any): PublicKeyCredentialCreationOptions {
  const processed = { ...options };
  
  if (processed.challenge) {
    processed.challenge = base64urlToBytes(processed.challenge);
  }
  
  if (processed.user && processed.user.id) {
    processed.user.id = base64urlToBytes(processed.user.id);
  }
  
  if (processed.excludeCredentials) {
    processed.excludeCredentials = processed.excludeCredentials.map((cred: any) => ({
      ...cred,
      id: base64urlToBytes(cred.id),
    }));
  }
  
  return processed;
}

/**
 * Post-processes the credential returned by navigator.credentials.create()
 * converting Uint8Array buffers into base64url strings for API transport.
 */
export function postProcessRegistrationResponse(credential: any): any {
  const responseObj = credential.response;
  
  return {
    id: credential.id,
    rawId: bytesToBase64url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: bytesToBase64url(responseObj.clientDataJSON),
      attestationObject: bytesToBase64url(responseObj.attestationObject),
      transports: typeof responseObj.getTransports === 'function' ? responseObj.getTransports() : ['internal']
    },
    authenticatorAttachment: credential.authenticatorAttachment
  };
}

/**
 * Pre-processes assertion options received from FastAPI, converting
 * challenge and credential IDs into Uint8Arrays.
 */
export function preProcessAuthenticationOptions(options: any): PublicKeyCredentialRequestOptions {
  const processed = { ...options };
  
  if (processed.challenge) {
    processed.challenge = base64urlToBytes(processed.challenge);
  }
  
  if (processed.allowCredentials) {
    processed.allowCredentials = processed.allowCredentials.map((cred: any) => ({
      ...cred,
      id: base64urlToBytes(cred.id),
    }));
  }
  
  return processed;
}

/**
 * Post-processes the credential returned by navigator.credentials.get()
 * converting Uint8Array buffers into base64url strings for API transport.
 */
export function postProcessAuthenticationResponse(credential: any): any {
  const responseObj = credential.response;
  
  return {
    id: credential.id,
    rawId: bytesToBase64url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: bytesToBase64url(responseObj.clientDataJSON),
      authenticatorData: bytesToBase64url(responseObj.authenticatorData),
      signature: bytesToBase64url(responseObj.signature),
      userHandle: responseObj.userHandle ? bytesToBase64url(responseObj.userHandle) : null
    },
    authenticatorAttachment: credential.authenticatorAttachment
  };
}
