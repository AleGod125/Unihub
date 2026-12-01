import { InjectionToken } from '@angular/core';

/**
 * Base URL of the UniHub Flask API. In development `/api` is proxied to the
 * Flask server (see `proxy.conf.json`), so the frontend never hardcodes a host.
 */
export const API_BASE_URL = new InjectionToken<string>('API_BASE_URL', {
  providedIn: 'root',
  factory: () => '/api/v1',
});
