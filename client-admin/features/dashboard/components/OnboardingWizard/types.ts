export interface OfferingItem {
  name: string;
  type?: string;
  description?: string;
  image_url?: string | null;
  attributes?: Record<string, any>;
  price_state?: string;
  price_min?: number;
  currency?: string;
}

export interface ActionItem {
  type: string;
  label: string;
  value: string;
}

export interface CrawledPage {
  path: string;
  url: string;
  status: string;
}

export interface CrawlResponse {
  business_name?: string;
  business_description?: string;
  business_type?: string;
  brand_color?: string;
  greeting?: string;
  chips?: string[];
  offerings?: OfferingItem[];
  customer_tasks?: any[];
  required_information?: Record<string, any>;
  actions?: ActionItem[];
  potential_issues?: string[];
  crawled_pages?: CrawledPage[];
  knowledge?: string;
}
