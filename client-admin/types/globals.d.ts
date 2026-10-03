import React from 'react';

declare global {
  namespace JSX {
    interface IntrinsicElements {
      "smart-agent-widget": React.DetailedHTMLProps<React.HTMLAttributes<HTMLElement> & {
        "data-tenant"?: string;
        "data-api"?: string;
        "data-inline"?: string;
      }, HTMLElement>;
    }
  }
}
