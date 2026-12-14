import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

/** Temporary route target until catalog/cart pages are implemented in a later phase. */
@Component({
  selector: 'app-coming-soon-page',
  imports: [RouterLink],
  templateUrl: './coming-soon.page.html',
  styleUrl: './coming-soon.page.scss',
})
export class ComingSoonPage {
  readonly title = input('Coming soon');
  readonly message = input('This part of the storefront is not built yet.');
}
