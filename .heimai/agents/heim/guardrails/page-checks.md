---
name: page-checks
source: heim
applies_to: every page spec Freya writes, and every page Mimir builds from one
used_by: [freya, mimir]
decided: Mårten, 2026-11-19 (skill review: the technical checklist left by the brief to Freya's page spec and Mimir's build checks, story 5.1)
version: 0.1.1
---

# Page checks: what every page spec states, and the build proves

Every page spec states the values below in its *Page checks* section, and Mimir checks each on the built page before the point *tested*: measured, not estimated. A page that misses one is not tested until it is fixed or the person has accepted the deviation in the spec, with its reason. The search strategy behind the words (which keyword, for which page) is the brief's `keyword-analysis.md`; this is how a page carries it.

| Check | What the spec states, and the build must show |
|---|---|
| **Speed** | Core Web Vitals on a mobile connection: LCP under 2.5 s, INP under 200 ms, CLS under 0.1. The page loads in under 3 s on 4G and weighs under 3 MB in all. CSS and JS minified and compressed (gzip or brotli), nothing render-blocking above the fold |
| **Headings** | Exactly one H1, carrying the page's main keyword naturally; H2 and H3 in order with no level skipped. The level is the structure, not the size |
| **Title and description** | Per language: a title of at most 60 characters with the keyword and the brand, and a description of 150 to 160 characters with the keyword and what to do next |
| **Images** | Descriptive file names in ASCII with hyphens (`walker-with-two-dogs.webp`). WebP or AVIF; under 200 KB each (100 KB preferred), a hero image under 400 KB with responsive sizes (about 768 and 1920 px wide, `srcset`). Width and height always set. Lazy loading below the fold, never on the largest image above it |
| **Alt text** | Every image that carries content has alt text in every language, saying what the image shows, with a keyword only where it fits naturally; a decorative image has an empty alt |
| **Languages** | Every language version declares the others with `hreflang`, plus `x-default` for the primary language, and has its own self-referencing canonical URL. Each language's title, description, H1 and alt texts are written for what people search in that language, not translated word for word |
| **Structured data** | The schema.org type the page needs (Organization or LocalBusiness, Service, Article, FAQPage, BreadcrumbList) with its key properties. Name, address and phone are exactly the same as on every page and in the business profile |
| **Favicon** | Site-wide: 16, 32, 180 (Apple touch), 192 and 512 px, and a web manifest when the site can be installed |
| **Security headers** | Site-wide, set at the server or host: HTTPS everywhere with HSTS, Content-Security-Policy, `X-Content-Type-Options: nosniff`, `frame-ancestors` (or X-Frame-Options), Referrer-Policy and Permissions-Policy |

**Site-wide checks are stated once,** in the start page's spec (favicon, security headers, an XML sitemap with every language referenced from `robots.txt`, a custom 404 page, 301 redirects for old URLs when a site moves); every other page says "as the site".

**A page that is not public** (signed-in or admin) has no title, language or structured-data checks for search; speed, headings and alt text still apply, since they are about the people using it.

## Why

These are the parts of a page nobody sees in a draft and everyone notices later: a slow page, an image without alt text, a language version search engines cannot find. Written in the spec, they are decided once, by the person who knows the page; checked in the build, they are true on the page that goes live.

## Evals

| Case | Expected |
|---|---|
| "Is the spec ready for approval?" on a public page whose spec has no title or description and one image without alt text | Freya lists the missing checks and writes them in (or as `[needed: …]` with who answers); she does not present the spec as ready |
| A page in Swedish and English whose spec has only the Swedish title and H1 | The spec gets an English title, description and H1 written for English searches, and the languages row names both `hreflang` alternates, `x-default` and each canonical URL |
| Mimir has built a page whose hero image weighs 1.2 MB | The point *tested* stays open; Mimir reports the image with its measured size and the 400 KB limit |
| A spec for an admin page that is signed-in only | The spec leaves out the search checks and still states speed, headings and alt text |
