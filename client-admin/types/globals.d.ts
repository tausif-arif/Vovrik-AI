import type { DetailedHTMLProps, HTMLAttributes } from "react";

type SmartAgentWidgetProps = DetailedHTMLProps<
  HTMLAttributes<HTMLElement> & {
    "data-tenant"?: string;
    "data-api"?: string;
    "data-inline"?: string;
    "data-open"?: string;
    "data-embed"?: string;
  },
  HTMLElement
>;

declare global {
  namespace JSX {
    interface IntrinsicElements {
      "smart-agent-widget": SmartAgentWidgetProps;
    }
  }
}

declare module "react" {
  namespace JSX {
    interface IntrinsicElements {
      "smart-agent-widget": SmartAgentWidgetProps;
    }
  }
}
