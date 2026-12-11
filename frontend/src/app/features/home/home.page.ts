import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith } from 'rxjs';
import { HealthService } from '../../core/api/health.service';

type BackendState = 'checking' | 'online' | 'offline';

@Component({
  selector: 'app-home-page',
  templateUrl: './home.page.html',
  styleUrl: './home.page.scss',
})
export class HomePage {
  private readonly healthService = inject(HealthService);

  protected readonly backendState = toSignal(
    this.healthService.getHealth().pipe(
      map((health): BackendState => (health.status === 'ok' ? 'online' : 'offline')),
      catchError(() => of<BackendState>('offline')),
      startWith<BackendState>('checking'),
    ),
    { requireSync: true },
  );
}
