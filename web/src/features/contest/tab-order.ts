// Intentional WCAG violation (W-WCAG +0.5): positive tabindex values scramble the focus
// order (2.4.3 Focus Order). The browser visits every positive value first, lowest to
// highest, and only then the elements with tabindex 0 (skip link, menu, footer).
//
// Visual order, top to bottom: sort, filter, reset, export, name, email, description, submit.
// Tab order: submit, export, name, sort, description, reset, email, filter.
export const TAB_ORDER = {
  submit: 1,
  export: 2,
  name: 3,
  sort: 4,
  description: 5,
  reset: 6,
  email: 7,
  filter: 8,
} as const;

// The five buttons above, and the buttons and checkbox of the keyboard trap panel, keep a
// visible focus ring (see wcag-demo.css): without it nobody could see the scrambled order or
// the trapped focus. The text fields need none (the caret shows it), and everything else on
// the page still has no ring (violation #1).
export const TAB_DEMO_CLASS = "wcag-tab-demo";
