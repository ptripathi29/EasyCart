import { TestBed } from '@angular/core/testing';
import { CartTokenStore } from './cart-token.store';

const STORAGE_KEY = 'easycart.cartToken';

describe('CartTokenStore', () => {
  let store: CartTokenStore;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({});
    store = TestBed.inject(CartTokenStore);
  });

  afterEach(() => localStorage.clear());

  it('returns null when no token is stored', () => {
    expect(store.getToken()).toBeNull();
  });

  it('saves and reads the raw token from localStorage', () => {
    store.saveToken('  raw-guest-token  ');

    expect(localStorage.getItem(STORAGE_KEY)).toBe('raw-guest-token');
    expect(store.getToken()).toBe('raw-guest-token');
  });

  it('clears the stored token', () => {
    store.saveToken('raw-guest-token');
    store.clearToken();

    expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
    expect(store.getToken()).toBeNull();
  });

  it('ignores blank tokens', () => {
    store.saveToken('   ');
    expect(store.getToken()).toBeNull();
  });
});
