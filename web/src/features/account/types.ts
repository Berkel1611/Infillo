/** What the user edits in the profile form (e-mail cannot be changed). */
export type ProfileInput = {
  username: string;
  first_name: string;
  last_name: string;
};

/** Portals connected to the account and whether it also has a password. */
export type SocialAccounts = {
  providers: string[];
  has_password: boolean;
};

export type ShippingAddress = {
  street: string;
  postal_code: string;
  city: string;
  phone: string;
};
