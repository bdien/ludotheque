import { Button, FormControl, Icon, InputLabel, MenuItem, Select, Typography } from "@mui/material";
import Box from "@mui/material/Box";
import { format } from "date-fns";
import { useEffect, useId, useState } from "react";
import { mutate as mutateSwr } from "swr";
import { updateBigItem, updateItem } from "../api/calls";
import type { ItemLastSeenGroup } from "../api/generated";
import { useItemsLastseen } from "../api/hooks";
import { AgeChip } from "../components/age_chip";
import InventoryItem from "../components/inventory_item";
import { Loading } from "../components/loading";

export function InventoryRev() {
  const [groupSelected, setGroupSelected] = useState<ItemLastSeenGroup | undefined>();
  const [item, setItem] = useState<number | null>(null);
  const { groups, mutate } = useItemsLastseen();
  const filterForm = useId();

  // Update groupSelected when groups are modified
  useEffect(() => {
    if (!groups || !groupSelected || groupSelected.name === "Tous") return;
    const updatedGroup = groups.find((g) => g.name === groupSelected.name);
    setGroupSelected(updatedGroup);
  }, [groups]);

  // When changing groups, select a new random item
  useEffect(() => {
    if (!groupSelected) return;

    if (!groupSelected.items.includes(item ?? 0)) {
      const randomIdx = Math.floor(Math.random() * groupSelected.items.length);
      setItem(groupSelected.items[randomIdx]);
    }
  }, [groupSelected]);

  // Chargement
  if (!groups) return <Loading label="Chargement de l'inventaire..." />;

  // Tous est trouvé
  if (groups.length === 0) {
    return (
      <Box sx={{ mx: "auto", textAlign: "center" }}>
        <Icon sx={{ opacity: 0.1, fontSize: "min(40vw, 250px)", mt: 4 }}>
          sentiment_very_satisfied
        </Icon>
        <br />
        Inventaire à jour
        <br />
        Tous est trouvé, merci !
      </Box>
    );
  }

  // Build "Tous" group for all items
  const groupAll: ItemLastSeenGroup = {
    name: "Tous",
    length: groups.reduce((sum, g) => sum + g.items.length, 0),
    items: groups.flatMap((g) => g.items),
  };
  // Set as default group
  if (!groupSelected || groupSelected.length === 0) {
    setGroupSelected(groupAll);
    return;
  }

  // Find item type (Find group name =="big" and search items)
  const bigGroup = groups.find((g) => g.name === "big");
  const bigitems = bigGroup?.items || [];
  const isBig = bigitems.includes(item ?? -1);

  function selectNextItem() {
    if (!groupSelected || !item) return;

    const idx = groupSelected.items.indexOf(item);
    if (idx === -1) {
      setGroupSelected(groupAll);
      return;
    }

    const newidx = (idx + 1) % groupSelected.items.length;
    setItem(groupSelected.items[newidx]);
  }

  // Declare an item as found
  function onClick(found: boolean) {
    if (!groupSelected || !item) return;

    // Skip current item
    if (!found) {
      selectNextItem();
      return;
    }

    // Update item
    if (isBig)
      updateBigItem(item, { lastseen: format(new Date(), "yyyy-MM-dd") }).then(() => {
        selectNextItem();
        mutate();
        mutateSwr(`/api/bigitems/${item}`);
      });
    else
      updateItem(item, { lastseen: format(new Date(), "yyyy-MM-dd") }).then(() => {
        selectNextItem();
        mutate();
        mutateSwr(`/api/items/${item}`);
      });
  }

  return (
    <>
      <Typography variant="h5" sx={{ py: 1, mb: 1 }}>
        Trouve le jeu
      </Typography>

      <FormControl fullWidth>
        <InputLabel id={filterForm}>Sélectionner le groupe</InputLabel>
        <Select
          labelId={filterForm}
          label="Sélectionner le groupe"
          value={groupSelected.name}
          onChange={(i) => {
            setItem(null);
            setGroupSelected(groups.find((g) => g.name === i.target.value) || groupAll);
          }}
        >
          <MenuItem key={groupAll.name} value={groupAll.name}>
            Tous : {groupAll.length > 1 ? `${groupAll.length} Jeux` : "1 Jeu"}
          </MenuItem>
          {groups.map((group) => (
            <MenuItem key={group.name} value={group.name}>
              {group.name !== "big" ? (
                <AgeChip age={Number(group.name)} />
              ) : (
                <AgeChip label="Gds Jeux" />
              )}
              &nbsp;&nbsp;{group.items.length > 1 ? `${group.items.length} Jeux` : "1 Jeu"}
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
            color="error"
            size="large"
            onClick={() => onClick(false)}
          >
            Passer
          </Button>
          <Button
            sx={{ flexGrow: 1, mx: 1, p: 2 }}
            variant="contained"
            color="success"
            size="large"
            onClick={() => onClick(true)}
          >
            Trouvé
          </Button>
        </Box>
        {item !== null && <InventoryItem id={item} isBig={isBig} />}
      </Box>
    </>
  );
}
