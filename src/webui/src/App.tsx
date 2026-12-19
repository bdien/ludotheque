import { useAuth0 } from "@auth0/auth0-react";
import { Alert, Box, Snackbar, Toolbar } from "@mui/material";
import { useEffect, useState } from "react";
import { Route, Switch } from "wouter";
import { getAccount, setToken } from "./api/calls";
import { useInfo } from "./api/hooks";
import { TopBar } from "./components/topbar";
import { BigItemEdit } from "./pages/bigitem_edit";
import { BigItemList } from "./pages/bigitem_list";
import { BigItemView } from "./pages/bigitem_view";
import { ItemEdit } from "./pages/item_edit";
import { ItemList } from "./pages/item_list";
import { ItemView } from "./pages/item_view";
import { Ledger } from "./pages/ledger";
import { Loan } from "./pages/loan";
import { LoanClose } from "./pages/loan_close";
import { Main } from "./pages/main";
import { UserEdit } from "./pages/user_edit";
import { UserList } from "./pages/user_list";
import { UserView } from "./pages/user_view";
import "./styles.css";
import { ErrorBoundary } from "./components/error_boundary";
import { Loading } from "./components/loading";
import { useGlobalStore } from "./hooks/global_store";
import { AccountLoans } from "./pages/account_loans";
import { Config } from "./pages/config";
import { Documents } from "./pages/documents";
import { Inventory } from "./pages/inventory";
import { InventoryRev } from "./pages/inventoryrev";
import { LateEmail } from "./pages/late_email";
import { LateLoans } from "./pages/late_loans";
import { NotFound } from "./pages/not_found";
import { PlanningRedirect } from "./pages/planning";
import { Stats } from "./pages/stats";
import { UserProfile } from "./pages/user_profile";

declare global {
  interface Window {
    umami?: {
      identify: (data: { name?: string; role: string }) => void;
      track: (event: string) => void;
    };
  }
}

function App() {
  const { info, error: infoError } = useInfo();
  const [authdone, setAuthDone] = useState(false);
  const globalStoreSetAccount = useGlobalStore((state) => state.setAccount);
  const globalStoreSetInfo = useGlobalStore((state) => state.setInfo);
  const snackbar = useGlobalStore((state) => state.snackbar);
  const hideSnackbar = useGlobalStore((state) => state.hideSnackbar);
  const { isAuthenticated, isLoading, getAccessTokenSilently, logout } = useAuth0();

  // Safety net: never block the UI forever if Auth0 is unreachable (PWA offline)
  useEffect(() => {
    const timer = setTimeout(() => setAuthDone(true), 5000);
    return () => clearTimeout(timer);
  }, []);

  // If info has changed, update global store
  useEffect(() => {
    if (info) {
      globalStoreSetInfo(info);
    }
  }, [info, globalStoreSetInfo]);

  // If user authentication changed
  useEffect(() => {
    if (isLoading) {
      return;
    }
    if (!isAuthenticated) {
      globalStoreSetAccount({ id: 0, role: "", rights: [] });
      window.umami?.identify({ role: "notlogged" });
      setAuthDone(true);
    } else {
      getAccessTokenSilently()
        .then((token) => {
          if (!token) throw new Error("No access token");
          setToken(token);
          return getAccount();
        })
        .then((data) => {
          if (data.id === 14) window.umami?.identify({ name: "Benoit", role: data.role });
          else window.umami?.identify({ role: data.role });
          globalStoreSetAccount(data);
          setAuthDone(true);
        })
        .catch(() => {
          // Stay in the app (no redirect): offline a redirect would kick the
          // user out of the PWA, online they are simply treated as a guest.
          logout({ openUrl: false });
          setAuthDone(true);
        });
    }
  }, [isLoading, isAuthenticated, logout, globalStoreSetAccount, getAccessTokenSilently]);

  // Offline-first: render as soon as auth is settled and /info either
  // arrived or definitively failed (store defaults then apply, e.g. PWA offline)
  if ((!info && !infoError) || !authdone) {
    return <Loading />;
  }

  return (
    <Box
      sx={{
        display: "flex",
        mx: "auto",
        maxWidth: 1700,
      }}
    >
      <TopBar width={225} />

      <Box
        component="main"
        sx={{
          height: "calc(100dvh - 110px)",
          flexGrow: 1,
          p: 1,
          width: { sm: `calc(100% - 240px)` },
          overflowX: "clip",
        }}
      >
        <Toolbar />
        <ErrorBoundary>
          <Switch>
            <Route path="/users" component={UserList} />
            <Route path="/users/new">
              {() => {
                return <UserEdit />;
              }}
            </Route>
            <Route path="/users/:id">
              {(params) => {
                return <UserView id={parseInt(params.id, 10)} />;
              }}
            </Route>
            <Route path="/users/:id/profile">
              {(params) => {
                return <UserProfile id={parseInt(params.id, 10)} />;
              }}
            </Route>
            <Route path="/users/:id/email">
              {(params) => {
                return <LateEmail id={parseInt(params.id, 10)} />;
              }}
            </Route>
            <Route path="/users/:id/edit">
              {(params) => {
                return <UserEdit key={params.id} id={parseInt(params.id, 10)} />;
              }}
            </Route>

            <Route path="/items" component={ItemList} />
            <Route path="/items/new">
              {() => {
                return <ItemEdit />;
              }}
            </Route>
            <Route path="/items/:id">
              {(params) => {
                return <ItemView id={parseInt(params.id, 10)} />;
              }}
            </Route>
            <Route path="/items/:id/edit">
              {(params) => {
                return <ItemEdit key={params.id} id={parseInt(params.id, 10)} />;
              }}
            </Route>

            <Route path="/bigitems" component={BigItemList} />
            <Route path="/bigitems/new">
              {() => {
                return <BigItemEdit />;
              }}
            </Route>
            <Route path="/bigitems/:id">
              {(params) => {
                return <BigItemView id={parseInt(params.id, 10)} />;
              }}
            </Route>
            <Route path="/bigitems/:id/edit">
              {(params) => {
                return <BigItemEdit key={params.id} id={parseInt(params.id, 10)} />;
              }}
            </Route>

            <Route path="/loans/new" component={Loan} />
            <Route path="/loans/late" component={LateLoans} />
            <Route path="/loans/:id/close">
              {(params) => {
                return <LoanClose id={parseInt(params.id, 10)} />;
              }}
            </Route>

            <Route path="/ledger" component={Ledger} />
            <Route path="/inventory" component={Inventory} />
            <Route path="/inventoryrev" component={InventoryRev} />
            <Route path="/documents" component={Documents} />
            <Route path="/config" component={Config} />
            <Route path="/stats" component={Stats} />
            <Route path="/account/loans" component={AccountLoans} />
            <Route path="/account">
              {() => {
                return <UserProfile />;
              }}
            </Route>

            <Route path="/planning" component={PlanningRedirect} />
            <Route path="/" component={Main} />
            <Route component={NotFound} />
          </Switch>

          {/* Only way I found to keep some space at the very bottom */}
          <Box
            sx={{
              height: "10px",
            }}
          ></Box>
        </ErrorBoundary>
      </Box>

      {/* Global Snackbar for notifications */}
      <Snackbar
        open={!!snackbar}
        autoHideDuration={5000}
        onClose={hideSnackbar}
        anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
      >
        <Alert
          onClose={hideSnackbar}
          severity={snackbar?.severity ?? "success"}
          variant="filled"
          sx={{ width: "100%" }}
        >
          {snackbar?.message}
        </Alert>
      </Snackbar>
    </Box>
  );
}

export default App;
