# SAPLOGUARD — Colour palette study

## Direction selected

**Cool-neutral light dashboard with a restrained blue action colour.** The layout, sizing, spacing, component structure and sticky navigation are retained from the spacing/nav version. This pass changes colours only.

The project is a monitoring dashboard, so neutral surfaces and dark slate text carry most of the interface. Blue marks navigation, links, focus and primary actions. Green is reserved for healthy/connected states. Amber is reserved for caution or warning states. Red is reserved for errors and dangerous conditions. Charts use separate, consistent series colours.

## Tokens

| Role | Hex | Use |
|---|---:|---|
| Page background | `#F1F4F7` | Overall canvas |
| Main surface | `#FFFFFF` | Panels, cards, tables, header |
| Secondary surface | `#F7F9FB` | Secondary groups and supporting areas |
| Main text | `#1E293B` | Headings and metric values |
| Supporting text | `#475569` | Labels and table values |
| Muted text | `#64748B` | Helper text and metadata |
| Border | `#DCE3EA` | Panel edges and separators |
| Primary blue | `#315DAB` | Primary buttons, selected navigation, focus and links |
| Blue hover | `#244A8B` | Hover and pressed emphasis |
| Blue tint | `#EAF0FA` | Selected and informational surfaces |
| Success green | `#168052` | Connected and healthy states only |
| Success tint | `#E8F4ED` | Positive status backgrounds |
| Warning amber | `#A96A1B` | Caution states |
| Danger red | `#B83B42` | Error and danger states |

## Research references

The palette was informed by the following product interfaces and public design systems. It is a synthesis, not a copy of any one brand.

1. **IBM Carbon** — neutral greys define most interface zones; blue is the primary action colour, while extra colours are used sparingly. https://www.carbondesignsystem.com/building-blocks/foundations/color/overview
2. **Atlassian Design System** — neutral colours carry most backgrounds and structure; saturated colours add meaning; semantic colours should not be replaced with generic accents. https://atlassian.design/foundations/color/
3. **Vercel Geist** — uses a small number of background levels, with the secondary background used sparingly; neutral grey is the default for text, borders and dividers. https://vercel.com/geist/colors
4. **GitHub Primer** — uses neutral ramps and semantic foreground/background roles for accent, success, attention and danger. https://primer.style/design/foundations/color/
5. **Supabase Design System** — separates the functional primary accent from brand identity and recommends using warning/destructive colours sparingly. https://supabase.com/design-system/docs/color-usage
6. **Material Design 3** — treats surface colours as the majority of the UI and uses distinct roles for primary, secondary and tertiary emphasis. https://m3.material.io/styles/color/roles
7. **Linear** — its interface refresh aimed for a crisp, less-saturated grey rather than an overly cool or muddy background. https://linear.app/now/behind-the-latest-design-refresh
8. **Plausible Analytics** — a real analytics interface built around a small set of headline metrics, a trend chart and supporting tables on a light neutral surface. https://plausible.io/simple-web-analytics
9. **Grafana** — useful reference for telemetry layouts, metric panels and multiple chart series on a light dashboard. https://grafana.com/blog/2022/04/26/set-up-and-observe-a-spring-boot-application-with-grafana-cloud-prometheus-and-opentelemetry/
10. **Shopify Polaris** — distinguishes the admin background from white primary surfaces and lightly subdued secondary surfaces. https://github.com/Shopify/polaris-tokens/blob/main/src/configs/base.ts
11. **Datadog** — provides sequential and diverging chart palettes and accessibility options for data visualisations. https://docs.datadoghq.com/dashboards/guide/widget_colors/
12. **New Relic** — describes a consistent and dynamic approach to telemetry colours to avoid collisions and make data easier to interpret. https://newrelic.com/blog/news/a-refreshed-modern-experience-introducing-new-relic-ui-updates
13. **AWS CloudWatch** — allows a consistent colour to be assigned to each metric across multiple graphs. https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Dashboards.html
14. **Linear Brand** — its official brand page identifies a subtle desaturated blue as the primary brand colour. https://linear.app/brand
15. **Atlassian Data Visualization** — further guidance for differentiated data-series palettes. https://atlassian.design/foundations/color/data-visualization/

## Scope of this pass

- Added `frontend/css/saploguard-palette.css` and linked it after the existing page stylesheets.
- Changed the browser theme colour metadata to the new light canvas.
- Updated chart tick, grid, series and score-ring colours in `frontend/js/app.js`.
- Did not change sizing, spacing, navigation layout, HTML structure, data labels, API calls, database or hardware logic.
