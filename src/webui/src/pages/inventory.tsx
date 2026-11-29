import { Button, TextField, Typography } from "@mui/material";
import Box from "@mui/material/Box";
import { debounce } from "@mui/material/utils";
import { format } from "date-fns";
import { createRef, useState } from "react";
import { mutate as mutateSwr } from "swr";
import { updateItem } from "../api/calls";
import { useItemsLastseen } from "../api/hooks";
import InventoryItem from "../components/inventory_item";
import { Loading } from "../components/loading";

export function Inventory() {
  const [itemId, setItemId] = useState<number | undefined>(undefined);
  const { items, mutate } = useItemsLastseen();
  if (!items) return <Loading />;

  const inputRef: React.RefObject<HTMLInputElement | null> = createRef();

  function onClick() {
    if (!itemId) return;
    updateItem(itemId, { lastseen: format(new Date(), "yyyy-MM-dd") }).then(() => {
      mutate();
      mutateSwr(`/api/items/${itemId}`);
      setItemId(undefined);
      if (inputRef.current) {
        inputRef.current.value = "";
        inputRef.current.focus();
      }
    });
  }

  return (
    <>
      <Typography variant="h5" sx={{ py: 1 }}>
        Entrez le numéro du jeu
      </Typography>

      <Box
        sx={{
          mt: 0,
          display: "flex",
          alignItems: "center",
        }}
      >
        <TextField
          inputRef={inputRef}
          style={{ width: "8em" }}
          type="number"
          onChange={debounce((e) => setItemId(parseInt(e.target.value, 10)), 400)}
        />

        {itemId ? (
          <Button
            sx={{ mx: 2, flexGrow: 1 }}
            variant="contained"
            color="success"
            size="large"
            onClick={onClick}
          >
            Marquer comme vu
          </Button>
        ) : (
          ""
        )}
      </Box>

      {itemId ? <InventoryItem id={itemId} /> : ""}
    </>
  );
}
