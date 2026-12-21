/*
 * Konfiguracja panelu Miasto Rozmów.
 * apiBase — adres Cloudflare Workera z API /api/events (produkcja).
 * dataUrl — opcjonalny bezpośredni adres JSON (używany przez kopię na Hugging Face).
 * Pusta wartość oznacza pominięcie danego źródła.
 */
window.MIASTO_ROZMOW_CONFIG = {
  apiBase: "https://miasto-rozmow-api.autodrogeria.workers.dev",
  dataUrl: "",
  dataLabel: ""
};
