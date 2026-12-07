import { Alert, Button, Card, CardContent, CardHeader, Typography } from "@mui/material";
import Box from "@mui/material/Box";
import { useEffect, useState } from "react";
import { emailUser } from "../api/calls";
import type { UserMailResult } from "../api/generated";
import { Loading } from "../components/loading";
import { ShortUser } from "../components/short_user";

interface LateEmailProps {
  id: number;
}

export function LateEmail(props: LateEmailProps) {
  const [email, setEmail] = useState<UserMailResult>();
  const [error, setError] = useState<string>("");

  useEffect(() => {
    emailUser(props.id, false).then((i) => setEmail(i));
  }, [props.id]);

  if (!email) return <Loading />;

  return (
    <Box>
      <Box sx={{ p: 2 }}>
        Le courriel suivant va être envoyé à "
        <ShortUser user_id={props.id} />"
      </Box>

      {error ? (
        <Alert severity="error" sx={{ my: 2, border: "1px solid #00000020" }}>
          {error}
        </Alert>
      ) : (
        ""
      )}

      <Card>
        <CardHeader title={email.title} subheader={`Pour: ${email.to}`} />
        <CardContent>
          <Typography
            variant="body2"
            dangerouslySetInnerHTML={{
              __html: email.body,
            }}
            sx={{
              color: "text.secondary",
            }}
          ></Typography>
        </CardContent>
      </Card>

      <Button
        variant="contained"
        fullWidth
        size="large"
        sx={{ mt: "20px", p: 1.5 }}
        onClick={() => {
          emailUser(props.id, true).then((data) => {
            if (data.sent) history.back();
            else if (data.error) setError(data.error);
          });
        }}
      >
        Envoyer
      </Button>

      <Button
        variant="outlined"
        fullWidth
        size="large"
        sx={{ mt: "15px" }}
        onClick={() => history.back()}
      >
        Annuler
      </Button>
    </Box>
  );
}
