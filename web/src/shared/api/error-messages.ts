import { ApiError } from "./client";

// Error of the whole request: the "code" field of the API response
const messages: Record<string, string> = {
  INVALID_CREDENTIALS: "Nieprawidłowy login lub hasło.",
  EMAIL_TAKEN:
    "Konto z tym adresem e-mail już istnieje. Zaloguj się albo użyj innego adresu.",
  USERNAME_TAKEN: "Ta nazwa użytkownika jest już zajęta. Wybierz inną.",
  NOT_AUTHENTICATED: "Sesja wygasła. Zaloguj się ponownie.",
  FORBIDDEN: "Nie masz uprawnień do tej operacji.",
  NOT_FOUND: "Nie znaleziono strony lub danych.",
  USER_NOT_FOUND: "Nie znaleziono użytkownika.",
  CANNOT_MODIFY_SELF: "Nie możesz zmienić własnego konta w tym miejscu.",
  CANNOT_MODIFY_ADMIN: "Nie można zmieniać kont administratorów.",
  THEME_NOT_FOUND: "Nie znaleziono takiego motywu. Odśwież stronę.",
  THEME_NAME_TAKEN: "Motyw o tej nazwie już istnieje. Wybierz inną nazwę.",
  THEME_LIMIT:
    "Można mieć najwyżej 50 motywów. Usuń któryś, aby dodać następny.",
  THEME_IS_DEFAULT:
    "Motyw domyślny nie może zostać usunięty. Najpierw ustaw domyślnym inny motyw.",
  CATEGORY_NOT_FOUND: "Nie znaleziono takiej kategorii.",
  CATEGORY_NAME_TAKEN:
    "Kategoria o tej nazwie już istnieje w tym miejscu. Wybierz inną nazwę.",
  CATEGORY_TOO_DEEP: "Kategorie mogą mieć najwyżej trzy poziomy.",
  CATEGORY_CYCLE:
    "Nie można przenieść kategorii do niej samej ani do jej podkategorii.",
  CATEGORY_NOT_EMPTY:
    "Nie można usunąć kategorii, która ma podkategorie lub produkty.",
  CATEGORY_NOT_MANAGED: "Nie zarządzasz tą kategorią.",
  USER_NOT_MODERATOR: "Do kategorii można przydzielić tylko moderatorów.",
  PRODUCT_NOT_FOUND: "Nie znaleziono takiego produktu.",
  VARIANT_NOT_FOUND: "Nie znaleziono wariantu tego produktu.",
  DUPLICATE_VARIANT:
    "Warianty nie mogą się powtarzać: kolor, materiał i rozmiar muszą się różnić.",
  PUBLISH_REQUIRES_VARIANT:
    "Aby opublikować produkt, dodaj co najmniej jeden wariant.",
  PUBLISH_REQUIRES_DESCRIPTION: "Aby opublikować produkt, uzupełnij jego opis.",
  COMMENT_NOT_FOUND: "Nie znaleziono takiego komentarza.",
  COMMENT_TOO_DEEP: "Odpowiedzi mogą mieć najwyżej trzy poziomy.",
  INVALID_PARENT: "Nie można odpowiedzieć na ten komentarz.",
  COMMENT_NOT_PENDING: "Ten komentarz został już rozpatrzony.",
  PRODUCT_NOT_PUBLISHED: "Ten produkt nie jest opublikowany.",
  PRODUCT_NOT_DRAFT:
    "Ten produkt nie jest szkicem, więc nie można go zgłosić do akceptacji.",
  PRODUCT_ALREADY_PUBLISHED: "Ten produkt jest już opublikowany.",
  PRODUCT_NOT_PENDING: "Ten produkt nie czeka już na akceptację.",
  PRODUCT_STATUS_CHANGED:
    "Status tego produktu zmienił się, zanim go opublikowano. Sprawdź jego aktualny stan.",
  NOTIFICATION_NOT_FOUND: "Nie znaleziono takiego powiadomienia.",
  VARIANT_OUT_OF_STOCK: "Ten wariant jest wyprzedany.",
  INSUFFICIENT_STOCK: "W magazynie nie ma tylu sztuk. Zmniejsz ilość.",
  QUANTITY_LIMIT: "W koszyku może być najwyżej 10 sztuk jednego wariantu.",
  CART_ITEM_NOT_FOUND: "Nie znaleziono tej pozycji w koszyku. Odśwież stronę.",
  CART_EMPTY: "Twój koszyk jest pusty.",
  SOCIAL_CANCELLED: "Anulowano logowanie przez portal.",
  SOCIAL_FAILED: "Nie udało się zalogować przez portal. Spróbuj ponownie.",
  SOCIAL_NO_EMAIL:
    "Portal nie udostępnił adresu e-mail, więc nie możemy założyć konta.",
  SOCIAL_EMAIL_TAKEN:
    "Konto z tym adresem e-mail już istnieje. Zaloguj się hasłem albo przez inny portal.",
  SOCIAL_ACCOUNT_BLOCKED: "To konto jest zablokowane.",
  SOCIAL_ALREADY_LINKED: "To konto portalu jest już połączone z innym kontem.",
  SOCIAL_LAST_LOGIN_METHOD:
    "Nie możesz rozłączyć ostatniego sposobu logowania.",
  SOCIAL_NOT_LINKED: "Ten portal nie jest połączony z Twoim kontem.",
  ADDRESS_REQUIRED: "Podaj adres wysyłki.",
  RECIPIENT_NAME_REQUIRED:
    "Podaj imię i nazwisko odbiorcy w profilu, aby złożyć zamówienie.",
  CART_ITEM_UNAVAILABLE:
    "Któryś produkt z koszyka nie jest już dostępny. Usuń go, aby złożyć zamówienie.",
  CART_TOTAL_CHANGED:
    "Cena w koszyku zmieniła się. Sprawdź nową kwotę i złóż zamówienie ponownie.",
  ORDER_NOT_FOUND: "Nie znaleziono takiego zamówienia.",
  ORDER_NOT_QUEUED: "To zamówienie nie czeka już w kolejce do druku.",
  ORDER_NOT_PRINTING: "To zamówienie nie jest w trakcie drukowania.",
  ORDER_NOT_AWAITING_PAYMENT: "To zamówienie nie czeka już na płatność.",
  ORDER_TOTAL_TOO_LOW: "Najmniejsza kwota zamówienia to 2,00 zł.",
  TOO_MANY_UNPAID_ORDERS:
    "Masz już 3 nieopłacone zamówienia. Opłać któreś z nich albo poczekaj, aż wygasną.",
  PAYMENT_PROCESSING:
    "Płatność jest przetwarzana. Poczekaj chwilę i odśwież stronę.",
  PAYMENT_PROVIDER_ERROR:
    "Nie udało się połączyć z operatorem płatności. Spróbuj ponownie za chwilę.",
  PAYMENTS_NOT_CONFIGURED: "Płatności są w tej instalacji wyłączone.",
  IMAGE_TOO_LARGE:
    "To zdjęcie jest za duże. Plik może mieć najwyżej 10 MB, a obraz 40 megapikseli.",
  UNSUPPORTED_IMAGE:
    "Ten plik nie jest obsługiwanym zdjęciem. Wgraj plik JPEG, PNG lub WebP.",
  IMAGE_LIMIT_REACHED:
    "Produkt ma już najwięcej zdjęć, ile można dodać (20). Usuń któreś, aby dodać następne.",
  IMAGE_NOT_FOUND: "Nie znaleziono tego zdjęcia. Odśwież stronę.",
  UPLOAD_HEADER_REQUIRED:
    "Nie udało się wgrać pliku. Odśwież stronę i spróbuj ponownie.",
  UNSUPPORTED_MEDIA_TYPE: "Serwer nie przyjął tego formatu danych.",
  VALIDATION_ERROR: "Sprawdź dane w formularzu.",
  TOO_MANY_REQUESTS: "Zbyt wiele prób. Spróbuj ponownie za chwilę.",
  INTERNAL_ERROR: "Wystąpił błąd serwera. Spróbuj ponownie za chwilę.",
  NETWORK_ERROR:
    "Brak połączenia z serwerem. Sprawdź internet i spróbuj ponownie.",
};

// Error of one form field: the "type" of an item in "fields" (DRF and Django validator codes)
const fieldMessages: Record<string, string> = {
  required: "To pole jest wymagane.",
  blank: "To pole jest wymagane.",
  min_length: "Wartość jest za krótka.",
  max_length: "Wartość jest za długa.",
  invalid: "Wartość jest nieprawidłowa.",
  invalid_choice: "Wybierz jedną z dostępnych opcji.",
  null: "To pole jest wymagane.",
  min_value: "Wartość jest za mała.",
  max_value: "Wartość jest za duża.",
  max_digits: "Wartość ma za dużo cyfr.",
  max_decimal_places: "Podaj najwyżej dwa miejsca po przecinku.",
  max_whole_digits: "Wartość jest za duża.",
  does_not_exist: "Wybrana pozycja nie istnieje.",
  duplicate: "Pozycje nie mogą się powtarzać.",
  duplicate_variant:
    "Warianty nie mogą się powtarzać: kolor, materiał i rozmiar muszą się różnić.",
  // Product description: codes of the server-side allowlist (api/apps/catalog/rich_text.py)
  invalid_document: "Opis ma nieprawidłowy format.",
  node_not_allowed: "Opis zawiera element, który nie jest dozwolony.",
  mark_not_allowed: "Opis zawiera formatowanie, które nie jest dozwolone.",
  attr_not_allowed: "Opis zawiera niedozwoloną właściwość.",
  link_not_allowed:
    "Opis zawiera niedozwolony link. Dozwolone są tylko adresy http i https.",
  document_too_large: "Opis jest zbyt długi lub zbyt zagnieżdżony.",
  invalid_username:
    "Nazwa użytkownika może zawierać tylko litery, cyfry oraz znaki . + - _",
  invalid_postal_code: "Podaj kod pocztowy w formacie 00-000.",
  invalid_phone: "Telefon może zawierać tylko cyfry, spacje i znak +.",
  password_too_short: "Hasło musi mieć co najmniej 8 znaków.",
  password_too_common: "To hasło jest zbyt popularne. Wybierz inne.",
  password_entirely_numeric: "Hasło nie może składać się z samych cyfr.",
  password_too_similar: "Hasło jest zbyt podobne do Twoich danych.",
};

const FALLBACK = "Ups! Coś poszło nie tak. Spróbuj ponownie za chwilę.";
const FIELD_FALLBACK = "Sprawdź to pole.";

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return messages[error.code] ?? FALLBACK;
  }
  return FALLBACK;
}

export function fieldErrorMessage(type: string): string {
  return fieldMessages[type] ?? FIELD_FALLBACK;
}
