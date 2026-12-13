import { Injectable } from '@angular/core';

const STORAGE_KEY = 'easycart.cartToken';

/**
 * Persists only the raw guest cart token (never the SHA-256 hash).
 * The backend stores the hash; the browser holds the secret used as `X-Cart-Token`.
 */
@Injectable({ providedIn: 'root' })
export class CartTokenStore {
  getToken(): string | null {
    if (!this.canUseStorage()) {
      return null;
    }
    const value = localStorage.getItem(STORAGE_KEY);
    const trimmed = value?.trim() ?? '';
    return trimmed.length > 0 ? trimmed : null;
  }

  saveToken(token: string): void {
    const trimmed = token.trim();
    if (!trimmed || !this.canUseStorage()) {
      return;
    }
    localStorage.setItem(STORAGE_KEY, trimmed);
  }

  clearToken(): void {
    if (!this.canUseStorage()) {
      return;
    }
    localStorage.removeItem(STORAGE_KEY);
  }

  private canUseStorage(): boolean {
    return typeof localStorage !== 'undefined';
  }
}
