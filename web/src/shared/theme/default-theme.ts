export type ThemeColors = {
  primary: string;
  secondary: string;
  accent: string;
};

// The colors of the default theme created by the themes migration (hex versions of the former
// base colors in public/theme.css). Used only when the API cannot be asked: the page must
// never be left without its stylesheet
export const DEFAULT_THEME_COLORS: ThemeColors = {
  primary: "#ef6c22",
  secondary: "#284972",
  accent: "#a1d862",
};
