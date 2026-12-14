import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    title: 'EasyCart',
    loadComponent: () => import('./features/home/home.page').then((m) => m.HomePage),
  },
  {
    path: 'products',
    title: 'Products · EasyCart',
    loadComponent: () =>
      import('./features/catalog/product-list.page').then((m) => m.ProductListPage),
  },
  {
    path: 'products/:slug',
    title: 'Product · EasyCart',
    loadComponent: () =>
      import('./features/catalog/product-detail.page').then((m) => m.ProductDetailPage),
  },
  {
    path: 'cart',
    title: 'Cart · EasyCart',
    loadComponent: () => import('./features/cart/cart.page').then((m) => m.CartPage),
  },
  {
    path: 'checkout',
    title: 'Checkout · EasyCart',
    loadComponent: () =>
      import('./features/checkout/checkout.page').then((m) => m.CheckoutPage),
  },
  {
    path: 'orders/:reference',
    title: 'Order · EasyCart',
    loadComponent: () =>
      import('./features/orders/order-confirmation.page').then(
        (m) => m.OrderConfirmationPage,
      ),
  },
  {
    path: '**',
    title: 'Not found · EasyCart',
    loadComponent: () =>
      import('./shared/coming-soon/coming-soon.page').then((m) => m.ComingSoonPage),
    data: {
      title: 'Page not found',
      message: 'That page does not exist yet.',
    },
  },
];
