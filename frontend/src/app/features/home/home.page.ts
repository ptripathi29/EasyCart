import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, forkJoin, map, of, startWith } from 'rxjs';
import { CategoryService } from '../../core/api/category.service';
import { ProductService } from '../../core/api/product.service';
import { Category, Product } from '../../core/api/models';
import { readApiErrorMessage } from '../../core/http/api-error';
import { HOME_HERO_IMAGE, categoryImageUrl } from '../../core/util/catalogue-imagery';
import { ProductCard } from '../../shared/product-card/product-card';

type HomeCatalogState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ok'; categories: Category[]; products: Product[] };

@Component({
  selector: 'app-home-page',
  imports: [RouterLink, ProductCard],
  templateUrl: './home.page.html',
  styleUrl: './home.page.scss',
})
export class HomePage {
  private readonly categories = inject(CategoryService);
  private readonly products = inject(ProductService);

  protected readonly heroImage = HOME_HERO_IMAGE;
  protected readonly imageForCategory = categoryImageUrl;

  protected readonly catalog = toSignal(
    forkJoin({
      categories: this.categories.listCategories(),
      products: this.products.listProducts({ page: 1, page_size: 8 }),
    }).pipe(
      map(
        ({ categories, products }): HomeCatalogState => ({
          status: 'ok',
          categories,
          products: products.items,
        }),
      ),
      catchError((error) =>
        of<HomeCatalogState>({
          status: 'error',
          message: readApiErrorMessage(error, 'Could not load the catalogue.'),
        }),
      ),
      startWith<HomeCatalogState>({ status: 'loading' }),
    ),
    { requireSync: true },
  );
}
