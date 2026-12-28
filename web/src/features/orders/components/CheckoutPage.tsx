"use client";

import {
  CloudAlertIcon,
  ShoppingBasket01Icon,
} from "@hugeicons/core-free-icons";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { useForm, type Path } from "react-hook-form";
import { toast } from "sonner";

import { useAddress } from "@/features/account/hooks";
import type { ShippingAddress } from "@/features/account/types";
import {
  cityRules,
  phoneRules,
  postalCodeRules,
  streetRules,
} from "@/features/account/validation";
import { useCurrentUser } from "@/features/auth/hooks";
import { useCart } from "@/features/cart/hooks";
import type { Cart } from "@/features/cart/types";
import { formatPrice, variantLabel } from "@/features/catalog/availability";
import { applyServerErrors } from "@/shared/api/apply-server-errors";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { Button } from "@/shared/ui/button";
import { Checkbox } from "@/shared/ui/checkbox";
import { FieldGroup } from "@/shared/ui/field";
import { FormAlert } from "@/shared/ui/form-alert";
import { FormField } from "@/shared/ui/form-field";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";
import { Spinner } from "@/shared/ui/spinner";

import { usePayOrder, usePlaceOrder } from "../hooks";

const FIELDS: readonly Path<ShippingAddress>[] = [
  "street",
  "postal_code",
  "city",
  "phone",
];

const EMPTY: ShippingAddress = {
  street: "",
  postal_code: "",
  city: "",
  phone: "",
};

export function CheckoutPage() {
  const cart = useCart();
  const address = useAddress();
  // The mutation lives here, not in the form: the cart is empty right after the order, the
  // form then disappears, and callbacks of a mutation owned by an unmounted form would not run
  // (no toast, no redirect). This component stays mounted, so they always do.
  const placeOrder = usePlaceOrder();
  const payOrder = usePayOrder();

  // After a successful order the cart is empty: wait for the navigation to the order instead
  // of flashing "empty cart" (the form stays mounted while the order is being sent)
  if (placeOrder.isSuccess || cart.isPending || address.isPending) {
    return <PageSpinner />;
  }
  if (cart.isError || address.isError) {
    return (
      <PageMessage
        icon={CloudAlertIcon}
        title="Nie udało się wczytać zamówienia"
        description="Sprawdź połączenie i spróbuj ponownie."
        action={
          <Button
            onClick={() => {
              void cart.refetch();
              void address.refetch();
            }}
          >
            Spróbuj ponownie
          </Button>
        }
      />
    );
  }
  if (cart.data.items.length === 0) {
    return (
      <PageMessage
        icon={ShoppingBasket01Icon}
        title="Twój koszyk jest pusty"
        description="Dodaj do niego produkty, aby złożyć zamówienie."
        action={
          <Button render={<Link href="/products" />} nativeButton={false}>
            Przeglądaj produkty
          </Button>
        }
      />
    );
  }
  if (cart.data.items.some((line) => line.issue !== null)) {
    return (
      <PageMessage
        icon={ShoppingBasket01Icon}
        title="Popraw koszyk"
        description="Któraś pozycja jest niedostępna albo nie ma jej tyle w magazynie."
        action={
          <Button render={<Link href="/cart" />} nativeButton={false}>
            Wróć do koszyka
          </Button>
        }
      />
    );
  }

  return (
    <CheckoutForm
      cart={cart.data}
      address={address.data}
      placeOrder={placeOrder}
      payOrder={payOrder}
    />
  );
}

type CheckoutFormProps = {
  cart: Cart;
  address: ShippingAddress | null;
  placeOrder: ReturnType<typeof usePlaceOrder>;
  payOrder: ReturnType<typeof usePayOrder>;
};

function CheckoutForm({
  cart,
  address,
  placeOrder,
  payOrder,
}: CheckoutFormProps) {
  const router = useRouter();
  const { data: user } = useCurrentUser();
  // The name is optional on the account but required to ship: it is the recipient
  const recipient = user ? `${user.first_name} ${user.last_name}`.trim() : "";
  const [remember, setRemember] = useState(address === null);
  const [generalError, setGeneralError] = useState<unknown>(null);
  // A second submit can arrive before React re-renders with `isPending`; the ref closes that gap
  const busy = useRef(false);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ShippingAddress>({ defaultValues: address ?? EMPTY });

  // The order exists from here on, so every failure leads to its page, which can retry
  function payFor(orderId: number) {
    payOrder.mutate(orderId, {
      onSuccess: ({ url }) => {
        // "Back" from the payment page should show the order, not this spent checkout
        window.history.replaceState(null, "", `/orders/${orderId}`);
        window.location.assign(url);
      },
      onError: (error) => {
        toast.error(errorMessage(error));
        router.push(`/orders/${orderId}`);
      },
    });
  }

  function submit(data: ShippingAddress) {
    if (busy.current) {
      return;
    }
    busy.current = true;
    setGeneralError(null);
    placeOrder.mutate(
      // expected_total: the amount shown on this page; if a price changed meanwhile the
      // server refuses (CART_TOTAL_CHANGED) instead of charging a different sum
      { address: { ...data, remember }, expected_total: cart.total },
      {
        onSuccess: (order) => {
          toast.success("Zamówienie zostało złożone.");
          payFor(order.id);
        },
        onError: (error) => {
          if (!applyServerErrors(error, setError, FIELDS)) {
            setGeneralError(error);
          }
        },
        onSettled: () => {
          busy.current = false;
        },
      },
    );
  }

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 px-4 py-8">
      <h1 className="text-3xl font-semibold">Zamówienie</h1>

      <div className="grid gap-8 md:grid-cols-[1fr_20rem]">
        <form
          // handleSubmit runs inside the event, not during render, so the ref may be read in submit()
          onSubmit={(event) => void handleSubmit(submit)(event)}
          noValidate
          aria-label="Dane do wysyłki"
        >
          <FieldGroup>
            {generalError !== null && (
              <FormAlert title="Nie udało się złożyć zamówienia">
                {errorMessage(generalError)}{" "}
                {generalError instanceof ApiError &&
                  generalError.code === "RECIPIENT_NAME_REQUIRED" && (
                    <Link href="/account" className="font-medium underline">
                      Przejdź do profilu
                    </Link>
                  )}
              </FormAlert>
            )}
            <p className="text-sm text-muted-foreground">
              Dostawa tylko na terenie Polski. Odbiorca: {recipient || "—"}.
              {user && !recipient && (
                <>
                  {" "}
                  <Link
                    href="/account"
                    className="rounded-sm font-medium text-foreground underline underline-offset-4"
                  >
                    Uzupełnij imię i nazwisko w profilu
                  </Link>
                  , aby złożyć zamówienie.
                </>
              )}
            </p>
            <FormField label="Ulica i numer" error={errors.street?.message}>
              {(control) => (
                <Input
                  {...control}
                  autoComplete="street-address"
                  {...register("street", streetRules)}
                />
              )}
            </FormField>
            <div className="grid gap-7 sm:grid-cols-[10rem_1fr] sm:gap-4">
              <FormField
                label="Kod pocztowy"
                description="Format 00-000."
                error={errors.postal_code?.message}
              >
                {(control) => (
                  <Input
                    {...control}
                    inputMode="numeric"
                    autoComplete="postal-code"
                    {...register("postal_code", postalCodeRules)}
                  />
                )}
              </FormField>
              <FormField label="Miejscowość" error={errors.city?.message}>
                {(control) => (
                  <Input
                    {...control}
                    autoComplete="address-level2"
                    {...register("city", cityRules)}
                  />
                )}
              </FormField>
            </div>
            <FormField
              label="Telefon (opcjonalnie)"
              description="Przydatny kurierowi."
              error={errors.phone?.message}
            >
              {(control) => (
                <Input
                  {...control}
                  type="tel"
                  autoComplete="tel"
                  {...register("phone", phoneRules)}
                />
              )}
            </FormField>
            <div className="flex items-center gap-2">
              <Checkbox
                id="remember-address"
                checked={remember}
                onCheckedChange={(checked) => setRemember(checked === true)}
              />
              <Label htmlFor="remember-address">
                Zapamiętaj ten adres w moim koncie
              </Label>
            </div>
            <Button type="submit" disabled={placeOrder.isPending}>
              {placeOrder.isPending && <Spinner data-icon="inline-start" />}
              {placeOrder.isPending
                ? "Składanie zamówienia..."
                : `Zamów i zapłać (${formatPrice(cart.total)})`}
            </Button>
          </FieldGroup>
        </form>

        <aside
          aria-label="Twoje zamówienie"
          className="flex h-fit flex-col gap-3 rounded-2xl border bg-card p-5 md:order-last"
        >
          <ul className="flex flex-col gap-2 text-sm">
            {cart.items.map((line) => (
              <li key={line.id} className="flex justify-between gap-3">
                <span>
                  {line.quantity} × {line.product_name}
                  <span className="block text-muted-foreground">
                    {variantLabel(line.variant)}
                  </span>
                </span>
                <span className="shrink-0">{formatPrice(line.line_total)}</span>
              </li>
            ))}
          </ul>
          <p className="flex justify-between border-t pt-3 font-semibold">
            <span>Razem</span>
            <span>{formatPrice(cart.total)}</span>
          </p>
          <Link
            href="/cart"
            className="text-sm text-muted-foreground underline"
          >
            Zmień zawartość koszyka
          </Link>
        </aside>
      </div>
    </div>
  );
}
