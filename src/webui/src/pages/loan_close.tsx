import Alert from "@mui/material/Alert";
import AlertTitle from "@mui/material/AlertTitle";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";
import { useEffect, useState } from "react";
import { useSWRConfig } from "swr";
import { navigate } from "wouter/use-browser-location";
import { closeLoan, fetchItem } from "../api/calls";
import type { Loan } from "../api/generated";
import { useLoan } from "../api/hooks";
import type { ItemModel } from "../api/models";
import { Loading } from "../components/loading";

interface LoanCloseProps {
  id: number;
}

export function LoanClose(props: LoanCloseProps) {
  const { loan } = useLoan(props.id);
  const { mutate } = useSWRConfig();
  const [editBusy, setEditBusy] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [item, setItem] = useState<ItemModel | null>(null);
  const queryParameters = new URLSearchParams(window.location.search);
  const returnPath = queryParameters.get("return");

  useEffect(() => {
    if (!loan) return;
    const { item } = loan;
    if (item) {
      fetchItem(item).then(setItem);
    }
  }, [loan]);

  if (!loan || !item) return <Loading />;
  const picture = item?.pictures?.length ? item.pictures[0] : "../../notavailable.webp";

  function onSubmit(loan: Loan) {
    setApiError(null);
    setEditBusy(true);

    closeLoan(loan.id)
      .then(() => {
        mutate(`/api/users/${loan.user}`);
        mutate(`/api/users/${loan.user}/history`);
        mutate(`/api/items/${loan.item}`);
        navigate(returnPath || "/");
      })
      .catch((err) => {
        console.log(err);
        setApiError("Erreur de communication");
      })
      .finally(() => setEditBusy(false));
  }

  return (
    <>
      <Typography
        variant="h5"
        sx={{
          color: "primary.main",
        }}
      >
        Retour de jeu
      </Typography>

      {apiError && (
        <Alert severity="error" variant="filled" sx={{ mb: 2 }}>
          {apiError}
        </Alert>
      )}

      {item.pictures && (
        <Box
          component="img"
          sx={{
            width: "100%",
            height: "30vh",
            objectFit: "contain",
          }}
          src={`/storage/img/${picture}`}
        />
      )}
      <Typography
        variant="h5"
        sx={{
          textAlign: "center",
          fontWeight: "bold",
          p: 2,
        }}
      >
        {item.name} ({item.id})
      </Typography>

      {item.notes ? (
        <Alert severity="info" elevation={1}>
          <AlertTitle>Notes</AlertTitle>
          {item.notes}
        </Alert>
      ) : (
        ""
      )}

      <Box sx={{ pt: 2 }}>
        <Typography
          sx={{
            fontWeight: 500,
          }}
        >
          Merci de vérifier le contenu du jeu
        </Typography>
        {item?.content && (
          <Typography
            component="div"
            style={{ whiteSpace: "pre-line" }}
            sx={{
              color: "text.secondary",
              p: 0,
            }}
          >
            <ul>
              {item.content.map((row, idx) => (
                <li key={idx}> {row}</li>
              ))}
            </ul>
          </Typography>
        )}
      </Box>

      <Button
        variant="contained"
        fullWidth
        color="secondary"
        loading={editBusy}
        size="large"
        sx={{ mt: "15px", p: 1.5 }}
        onClick={() => onSubmit(loan)}
      >
        Rendre
      </Button>

      <Button
        variant="outlined"
        fullWidth
        size="large"
        sx={{ mt: "20px" }}
        onClick={() => navigate(returnPath || "/")}
      >
        Annuler
      </Button>
    </>
  );
}
