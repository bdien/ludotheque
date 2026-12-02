import { Button, FormControl, InputLabel, MenuItem, Select, Typography } from "@mui/material";
import Box from "@mui/material/Box";
import { format } from "date-fns";
import { useEffect, useId, useState } from "react";
import { mutate as mutateSwr } from "swr";
import { updateItem } from "../api/calls";
import { type ItemLastseenEntry, useItemsLastseen } from "../api/hooks";
import { AgeChip } from "../components/age_chip";
import InventoryItem from "../components/inventory_item";

function randomItem(items: ItemLastseenEntry[], filterAge: number) {
  const itemsFiltered = items?.filter((i) => filterAge === -1 || i.age === filterAge);
  return itemsFiltered[Math.floor(Math.random() * itemsFiltered.length)].id;
}

export function InventoryRev() {
  const [filterAge, setFilterAge] = useState<number>(-1);
  const { items, mutate } = useItemsLastseen();
  const [itemId, setItemId] = useState<number>(0);
  const ageFilterForm = useId();

  useEffect(() => {
    if (!items || items.length === 0) return;
    setItemId(randomItem(items, filterAge));
  }, [items, filterAge]);

  if (!items) return "Loading";

  function onClick(found: boolean) {
    if (itemId === 0) return;
    if (!found && items) {
      setItemId(randomItem(items, filterAge));
      return;
    }
    updateItem(itemId, { lastseen: format(new Date(), "yyyy-MM-dd") }).then(() => {
      mutate();
      mutateSwr(`/api/items/${itemId}`);
    });
  }

  // Build number of items per age
  const age_items = new Map();
  [0, 2, 4, 6, 8, 10].forEach((age) => {
    const nb = items.filter((i) => i.age === age).length;
    if (nb) age_items.set(age, nb);
  });

  if (items.length === 0) return "Tout est trouvé, merci";

  return (
    <>
      <Typography variant="h5" sx={{ py: 1, mb: 1 }}>
        Trouve le jeu
      </Typography>

      <FormControl fullWidth>
        <InputLabel id={ageFilterForm}>Filtrer sur l'age</InputLabel>
        <Select
          labelId={ageFilterForm}
          value={filterAge}
          label="Filtrer sur l'age"
          onChange={(i) => setFilterAge(i.target.value)}
        >
          <MenuItem key={-1} value={-1}>
            Tous ({items.length} Jeux)
          </MenuItem>
          {Array.from(age_items).map(([age, nb]) => (
            <MenuItem value={age} key={age}>
              <AgeChip age={age} />
              &nbsp;&nbsp;({nb} Jeux)
            </MenuItem>
          ))}
        </Select>
      </FormControl>

      <Box
        sx={{
          display: "inline",
        }}
      >
        <Box
          sx={{
            display: "flex",
            justifyContent: "space-around",
            my: 2,
          }}
        >
          <Button
            sx={{ flexGrow: 1, mx: 1, p: 2 }}
            variant="contained"
            color="success"
            size="large"
            onClick={() => onClick(true)}
          >
            Trouvé
          </Button>
          <Button
            sx={{ flexGrow: 1, mx: 1, p: 2 }}
            variant="contained"
            color="error"
            size="large"
            onClick={() => onClick(false)}
          >
            Passer
          </Button>
        </Box>
        <InventoryItem id={itemId} />
      </Box>
    </>
  );
}
