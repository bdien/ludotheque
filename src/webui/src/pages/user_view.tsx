import { TabContext, TabList, TabPanel } from "@mui/lab";
import { Tab } from "@mui/material";
import Box from "@mui/material/Box";
import { useState } from "react";
import { useUser } from "../api/hooks";
import { Loading } from "../components/loading";
import { MiniUser } from "../components/mini_user";
import { UserFavorites } from "../components/user_favorites";
import { UserHistory } from "../components/user_history";
import { UserLoans } from "../components/user_loans";
import { useGlobalStore } from "../hooks/global_store";

interface UserViewProps {
  id: number;
}

export function UserView(props: UserViewProps) {
  const { account } = useGlobalStore();
  const { user, error, mutate } = useUser(props.id);
  const [tabIndex, setTabIndex] = useState("loans");

  if (error) return <div>Impossible de charger: {error}</div>;
  if (!user || !mutate) return <Loading />;

  return (
    <>
      <MiniUser display_loans={false} user={user} />

      <TabContext value={tabIndex}>
        {/* Only display tabs if allowed */}
        {(account?.id === user.id || account?.rights.includes("user_list")) && (
          <Box sx={{ borderBottom: 1, borderColor: "divider" }}>
            <TabList variant="fullWidth" onChange={(_event, value) => setTabIndex(value)}>
              <Tab label="Emprunts" value="loans" />
              {(account?.id === user.id || account?.rights.includes("user_manage")) && (
                <Tab label="Historique" value="history" />
              )}
              {account?.id === user.id && <Tab label="Favoris" value="favorites" />}
            </TabList>
          </Box>
        )}

        <TabPanel value="loans" sx={{ p: 0, pt: 2 }}>
          <UserLoans
            userId={user.id}
            loans={user.loans ?? []}
            buttons={account?.rights.includes("loan_manage")}
          />
        </TabPanel>

        <TabPanel value="history" sx={{ p: 0, pt: 1 }}>
          <UserHistory id={user.id} />
        </TabPanel>

        <TabPanel value="favorites" sx={{ p: 0, pt: 2 }}>
          <UserFavorites userId={user.id} userFavorites={user.favorites} />
        </TabPanel>
      </TabContext>
    </>
  );
}
