import { TabContext, TabList, TabPanel } from "@mui/lab";
import { Button, Paper, Tab } from "@mui/material";
import Box from "@mui/material/Box";
import Icon from "@mui/material/Icon";
import { useState } from "react";
import { useUser } from "../api/hooks";
import { Loading } from "../components/loading";
import { MiniUser } from "../components/mini_user";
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
  const [calInfoShown, setCalInfoShown] = useState(false);

  if (error) return <div>Impossible de charger: {error}</div>;
  if (!user || !mutate) return <Loading />;

  const calendarUrl = user.calendar_token
    ? `${window.location.origin}/api/calendar/${user.calendar_token}.ics`
    : null;

  const copyCalendarUrl = () => {
    if (calendarUrl) {
      navigator.clipboard.writeText(calendarUrl);
      setCalInfoShown(true);
    }
  };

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
            </TabList>
          </Box>
        )}

        <TabPanel value="loans" sx={{ p: 0, pt: 2 }}>
          <UserLoans
            userId={user.id}
            loans={user.loans ?? []}
            buttons={account?.rights.includes("loan_manage")}
          />
          {calendarUrl &&
            user.loans &&
            (account?.id === user.id || account?.rights.includes("user_manage")) && (
              <>
                <Button
                  variant="contained"
                  color="info"
                  startIcon={<Icon>calendar_today</Icon>}
                  onClick={copyCalendarUrl}
                >
                  Ajouter au calendrier
                </Button>
                <Box
                  component={Paper}
                  elevation={1}
                  hidden={!calInfoShown}
                  style={{ textAlign: "justify" }}
                  sx={{
                    p: 2,
                    mt: 2,
                  }}
                >
                  Le lien a été copié dans votre presse-papier.
                  <br />
                  Vous pouvez coller ce lien dans votre application de calendrier pour retrouver vos
                  emprunts en cours.
                  <br />
                  <ul>
                    <li>
                      <a href="https://www.onecal.io/fr/blog/how-to-subscribe-to-a-web-ics-calendar-in-google-calendar">
                        Google Calendar
                      </a>
                    </li>
                    <li>
                      <a href="https://www.onecal.io/fr/blog/how-to-subscribe-to-a-web-ics-calendar-in-outlook">
                        Outlook
                      </a>
                    </li>
                  </ul>
                </Box>
              </>
            )}
        </TabPanel>

        <TabPanel value="history" sx={{ p: 0, pt: 1 }}>
          <UserHistory id={user.id} />
        </TabPanel>
      </TabContext>
    </>
  );
}
