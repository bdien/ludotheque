import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Icon from "@mui/material/Icon";
import ListItemIcon from "@mui/material/ListItemIcon";
import ListItemText from "@mui/material/ListItemText";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import Typography from "@mui/material/Typography";
import { addMonths } from "date-fns";
import { useEffect, useState } from "react";
import { useSWRConfig } from "swr";
import { useLocation } from "wouter";
import { createLoan, fetchItem, fetchUser } from "../api/calls";
import type { Item } from "../api/generated";
import { useInfo } from "../api/hooks";
import type { LoanCreateResult, User } from "../api/models";
import { ItemSearch } from "../components/item_search";
import { LoanItemTable, type LoanItemTableEntry } from "../components/loan_item_table";
import { UserSearch } from "../components/user_search";
import { useGlobalStore } from "../hooks/global_store";

const fakeItemAdhesion: Item = {
  id: -1,
  name: "Adhésion",
  age: 0,
  status: "in",
  created_at: new Date().toISOString(),
};
const fakeItemCarte: Item = {
  id: -2,
  name: "Remplissage carte",
  age: 0,
  status: "in",
  created_at: new Date().toISOString(),
};

export function Loan() {
  const queryParameters = new URLSearchParams(window.location.search);
  const initialItem = queryParameters.get("item");
  const initialUser = queryParameters.get("user");
  const { mutate } = useSWRConfig();
  const { info } = useInfo();
  const showSnackbar = useGlobalStore((state) => state.showSnackbar);
  const [_location, setLocation] = useLocation();
  const [editBusy, setEditBusy] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [items, setItems] = useState<Item[]>([]);
  const [loanResult, setLoanResult] = useState<LoanCreateResult | null>(null);
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);
  const openAdd = Boolean(anchorEl);
  const menuAddLoanOpen = (event: React.MouseEvent<HTMLButtonElement>) => {
    setAnchorEl(event.currentTarget);
  };
  const menuAddLoanClose = () => {
    setAnchorEl(null);
  };

  useEffect(() => {
    if (!user || !items.length) {
      setLoanResult(null);
      return;
    }

    createLoan(
      user.id,
      items.map((i) => i.id),
      true,
    ).then(setLoanResult);
  }, [user, items]);

  function onSubmit(user: User, items: Item[]) {
    setApiError(null);
    setEditBusy(true);

    createLoan(
      user.id,
      items.map((i) => i.id),
      false,
    )
      .then(() => {
        navigator.vibrate?.(30);
        mutate(`/api/users/${user.id}`);
        items.map((i) => mutate(`/api/items/${i.id}`));
        showSnackbar("Emprunt enregistré");
        setLocation(`/users/${user.id}`);
      })
      .catch((err) => {
        console.log(err);
        setApiError("Erreur de communication");
      })
      .finally(() => setEditBusy(false));
  }

  function itemPrice(item: Item) {
    if (!info) return 0;

    if (item.id === -1) return info.pricing.yearly;
    if (item.id === -2) return info.pricing.card;
    if (info.summer_mode) return info.pricing.regular_summer;
    return info.pricing.regular;
  }

  function addItem(item: Item) {
    if (items.some((i) => i.id === item.id)) return;
    setItems((current) => [...current, item]);
  }
  function removeItem(item: Item) {
    const idx = items.indexOf(item);
    if (idx !== -1) removeItemIndex(idx);
  }

  // Transform items into LoanItemTableEntry
  const loanItems: LoanItemTableEntry[] = items.map((i, idx) => {
    const simulatedPrice = loanResult?.items_cost[idx];
    return {
      id: i.id,
      age: i.age,
      name: i.name,
      price: itemPrice(i),
      is_extension: Boolean(i.bases && i.bases?.length > 0),
      simulatedPrice,
      offered:
        loanResult != null &&
        i.id > 0 &&
        simulatedPrice === 0 &&
        itemPrice(i) > 0 &&
        user?.role === "user",
    };
  });

  // Function to remove a specific index
  function removeItemIndex(idx: number) {
    setItems((items) => [...items.slice(0, idx), ...items.slice(idx + 1)]);
  }

  // Show "Adhésion" only if subscription expires in less than 8 months
  // (or is missing/invalid, or already expired)
  const showAdhesion =
    !!user && (!user.subscription || new Date(user.subscription) <= addMonths(new Date(), 8));

  // Function to add/remove items when changing user
  function changeUser(user: User | null) {
    // If user must renew its subscription, add it to the loans
    if (user && new Date(user?.subscription ?? "") <= new Date()) addItem(fakeItemAdhesion);
    else removeItem(fakeItemAdhesion);

    setUser(user);
  }

  if (initialItem || initialUser) {
    window.history.replaceState({}, document.title, location.href.split("?")[0]);
  }
  if (initialItem) fetchItem(parseInt(initialItem, 10)).then(addItem);
  if (initialUser) fetchUser(parseInt(initialUser, 10)).then(changeUser);

  return (
    <Box sx={{ m: 0.5 }}>
      {apiError && (
        <Alert severity="error" variant="filled" sx={{ mb: 2 }}>
          {apiError}
        </Alert>
      )}

      <Box sx={{ mb: 2 }}>
        <Typography variant="h5" sx={{ mb: 1 }}>
          Emprunteur
        </Typography>
        <UserSearch user={user} setUser={changeUser} />
      </Box>

      <Box sx={{ mb: 2 }}>
        <Typography variant="h5" sx={{ mb: 1 }}>
          Jeux
        </Typography>

        {info &&
          (user?.loans?.length ?? 0) + items.filter((i) => i.id > 0).length >=
            info.loan.maxitems && (
            <Alert severity="warning" variant="filled" sx={{ mb: 1 }}>
              Le maximum d'emprunts ({info.loan.maxitems}) a été atteint.
              <br />
              Il est recommandé de ne pas ajouter d'autres jeux.
            </Alert>
          )}

        <Box
          sx={{
            display: "flex",
            mb: 1.5,
          }}
        >
          <ItemSearch setItem={addItem} excludesIds={items.map((i) => i.id)} />

          <Button onClick={menuAddLoanOpen}>
            <Icon>add</Icon>
          </Button>
          <Menu anchorEl={anchorEl} open={openAdd} onClose={menuAddLoanClose}>
            {/* Adhésion */}
            {showAdhesion && (
              <MenuItem
                onClick={() => {
                  addItem(fakeItemAdhesion);
                  menuAddLoanClose();
                }}
              >
                <ListItemIcon>
                  <Icon>credit_score</Icon>
                </ListItemIcon>
                <ListItemText>Adhésion</ListItemText>
              </MenuItem>
            )}

            {/* Carte d'emprunt */}
            <MenuItem
              onClick={() => {
                addItem(fakeItemCarte);
                menuAddLoanClose();
              }}
            >
              <ListItemIcon>
                <Icon>loyalty</Icon>
              </ListItemIcon>
              <ListItemText>Remplissage carte</ListItemText>
            </MenuItem>
          </Menu>
        </Box>
        <LoanItemTable items={loanItems} removeItem={removeItemIndex} />
      </Box>

      {loanResult && (
        <Box>
          {info?.summer_mode && (
            <Typography sx={{ mb: 1 }}>
              Retour pour le{" "}
              {new Date(loanResult.stop_date).toLocaleString("fr-FR", {
                weekday: "long",
                day: "numeric",
                month: "long",
              })}
              {info?.summer_mode && " (Mode été 🌞)"}
            </Typography>
          )}
          <Typography variant="h5" sx={{ mb: 0 }}>
            Total
          </Typography>
          <Typography sx={{ mr: "10%" }} align="right" variant="h2">
            <b>{loanResult.topay.real}€</b>
          </Typography>

          {loanResult.topay.credit || user?.role !== "user" ? (
            <Box sx={{ textAlign: "right", mr: "10%" }}>
              {loanResult.topay.credit > 0 && `${loanResult.topay.credit}€ pris sur la carte`}
              {user?.role === "benevole" && "Bénévole"}
              {user?.role === "admin" && "Membre du Bureau"}
            </Box>
          ) : (
            ""
          )}
        </Box>
      )}

      <Button
        variant="contained"
        fullWidth
        size="large"
        color="secondary"
        loading={editBusy}
        disabled={!items.length || !user}
        sx={{ mt: "15px", p: 1.5 }}
        onClick={() => onSubmit(user as User, items)}
      >
        Valider
      </Button>

      <Button
        variant="outlined"
        fullWidth
        size="large"
        sx={{ mt: "20px" }}
        onClick={() => history.back()}
      >
        Annuler
      </Button>
    </Box>
  );
}
