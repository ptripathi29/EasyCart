/** Mirrors backend `CategoryRead` / `CategorySummary` / `CategoryListResponse`. */

export interface CategorySummary {
  id: number;
  name: string;
  slug: string;
}

export interface Category {
  id: number;
  name: string;
  slug: string;
  description: string | null;
  created_at: string;
}

export interface CategoryListResponse {
  items: Category[];
}
