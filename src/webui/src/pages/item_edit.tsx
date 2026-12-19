import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Checkbox from "@mui/material/Checkbox";
import Chip from "@mui/material/Chip";
import FormControl from "@mui/material/FormControl";
import FormControlLabel from "@mui/material/FormControlLabel";
import Icon from "@mui/material/Icon";
import InputAdornment from "@mui/material/InputAdornment";
import InputLabel from "@mui/material/InputLabel";
import MenuItem from "@mui/material/MenuItem";
import Select from "@mui/material/Select";
import Slider from "@mui/material/Slider";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell, { tableCellClasses } from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableRow from "@mui/material/TableRow";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { navigate } from "wouter/use-browser-location";
import { createItem, deleteItem, updateItem } from "../api/calls";
import type { Item, ItemIDName } from "../api/generated";
import { useCategories, useItem, useItems } from "../api/hooks";
import { AgeChip } from "../components/age_chip";
import { ImageChooser } from "../components/image_chooser";
import { ItemSearch } from "../components/item_search";
import { useGlobalStore } from "../hooks/global_store";
import { useConfirm } from "../hooks/useConfirm";

function newItem(): Item {
  return {
    id: 0,
    name: "",
    age: 8,
    status: "in",
    enabled: false,
    created_at: new Date().toISOString().slice(0, 10),
  };
}

interface ItemEditProps {
  id?: number;
}

const marks = [
  {
    value: 1,
    label: "1",
  },
  {
    value: 2,
    label: "2",
  },
  {
    value: 4,
    label: "4",
  },
  {
    value: 8,
    label: "8",
  },
  {
    value: 10,
    label: "10",
  },
  {
    value: 16,
    label: "∞",
  },
];

interface FormValues {
  id: number;
  players: number[];
  name: string;
  description: string;
  categories: number[];
  age: number;
  gametime: number;
  outside: boolean;
  disabled: boolean;
  content: string;
  notes: string;
  free: boolean;
}

export function ItemEdit(props: ItemEditProps) {
  const { item: fetchedItem, error, mutate } = useItem(props.id);
  // Pas d'id => nouveau jeu : pas de requête, on part des valeurs par défaut.
  const item = fetchedItem ?? (props.id ? undefined : newItem());
  const { items, mutate: mutateItems } = useItems();
  const [editBusy, setEditBusy] = useState<boolean>(false);
  const [deleteBusy, setDeleteBusy] = useState<boolean>(false);
  const initialItemId = item?.id;
  const { categories } = useCategories();
  const [apiError, setApiError] = useState<string | null>(null);
  // Pictures as edited in the chooser (null = untouched, use server values)
  const [pictures, setPictures] = useState<string[] | null>(null);
  // Base games (null = untouched, keep server links as-is on save)
  const [baseGames, setBaseGames] = useState<number[] | null>(null);
  const { register, control, handleSubmit, watch } = useForm<FormValues>();
  const { account } = useGlobalStore();
  const { ConfirmDialog, confirmPromise } = useConfirm(
    "Suppression du jeu",
    "Cela supprimera définitivement tout son historique d'emprunts.",
  );

  function searchSimilarItemName(name: string): ItemIDName[] {
    if (!items) return [];

    const normalize = (value: string) =>
      value
        .normalize("NFD")
        .replace(/\p{Diacritic}/gu, "")
        .toLowerCase()
        .replace(/[^\p{L}\p{N}]+/gu, " ")
        .replace(/\s+/g, " ")
        .trim();

    // Edit distance between two strings, using two rows to stay memory-light.
    const levenshtein = (a: string, b: string) => {
      if (a === b) return 0;
      if (!a.length) return b.length;
      if (!b.length) return a.length;

      let previous = Array.from({ length: b.length + 1 }, (_, i) => i);
      for (let i = 1; i <= a.length; i++) {
        const current = [i];
        for (let j = 1; j <= b.length; j++) {
          const cost = a[i - 1] === b[j - 1] ? 0 : 1;
          current[j] = Math.min(current[j - 1] + 1, previous[j] + 1, previous[j - 1] + cost);
        }
        previous = current;
      }
      return previous[b.length];
    };

    const query = normalize(name);
    if (!query) return [];

    const matches: { item: ItemIDName; score: number }[] = [];
    for (const candidate of items.values()) {
      if (item?.id && candidate.id === item.id) continue;

      const normalizedCandidate = normalize(candidate.name);
      if (!normalizedCandidate) continue;

      let score: number;
      if (query === normalizedCandidate) {
        score = 1;
      } else if (
        query.length >= 3 &&
        normalizedCandidate.length >= 3 &&
        (query.includes(normalizedCandidate) || normalizedCandidate.includes(query))
      ) {
        score = 0.9;
      } else {
        const distance = levenshtein(query, normalizedCandidate);
        score = 1 - distance / Math.max(query.length, normalizedCandidate.length);
      }

      if (score >= 0.72) matches.push({ item: candidate, score });
    }

    // Too many matches = keyword too popular, ignore
    if (matches.length > 3) return [];

    return matches
      .sort((a, b) => b.score - a.score || a.item.name.localeCompare(b.item.name, "fr"))
      .map(({ item }) => item);
  }

  function itemName(item_id: number) {
    if (!items) return `Jeu #${item_id}`;
    const item = items.get(item_id);
    return item?.name || `Jeu #${item_id}`;
  }

  function onSubmit(item: Item, data: FormValues) {
    setEditBusy(true);
    setApiError(null);

    // Prepare data (on a copy, never mutate NEW_ITEM or the SWR cache)
    const updatedItem: Item = { ...item };
    updatedItem.id ||= data.id;
    updatedItem.players_min = data.players[0];
    updatedItem.players_max = data.players[1];
    updatedItem.name = data.name.trim();
    updatedItem.description = data.description.trim();
    if (Array.isArray(data.categories)) updatedItem.categories = data.categories;
    else
      updatedItem.categories = (data.categories as string)
        .split(",")
        .filter((i) => i.trim() !== "")
        .map((i) => parseInt(i, 10));
    updatedItem.age = data.age;
    updatedItem.gametime = data.gametime;
    updatedItem.outside = data.outside;
    updatedItem.free = data.free;
    updatedItem.enabled = !data.disabled;
    updatedItem.notes = data.notes.trim();
    updatedItem.content = data.content.trim()
      ? data.content
          .trim()
          .split("\n")
          .map((i) => i.trim())
      : [];

    // Pictures: only send when edited (null = untouched)
    const payload: Record<string, unknown> = { ...updatedItem };
    if (pictures !== null) payload.pictures = pictures;

    // Base game links: only send when edited (null = untouched)
    if (baseGames === null) {
      delete payload.bases;
    } else {
      payload.bases = baseGames;
    }

    // Update or create item
    const promise = initialItemId ? updateItem(updatedItem.id ?? 0, payload) : createItem(payload);
    promise
      .then((result) => {
        // Error
        if ("detail" in result) {
          setApiError(result.detail);
          return;
        }
        if (mutate) mutate();
        mutateItems();
        navigate(`/items/${result.id}`, { replace: true });
      })
      .catch((err) => {
        console.log(err);
        setApiError("Erreur de communication");
      })
      .finally(() => setEditBusy(false));
  }

  async function onDelete(itemId: number) {
    const answer = await confirmPromise();
    if (!answer) return;

    setDeleteBusy(true);
    deleteItem(itemId)
      .then(() => {
        mutateItems();
        navigate("/items", { replace: true });
      })
      .catch((error) => {
        console.error(error);
        setApiError("Erreur de communication");
      })
      .finally(() => setDeleteBusy(false));
  }

  if (error) return <div>Server error: {error.cause}</div>;
  if (!item) return;

  const watchedName = watch("name");
  const similarItems = searchSimilarItemName(watchedName ?? item.name);

  const currentBases: number[] = baseGames ?? item.bases ?? [];
  const currentPictures = pictures ?? item.pictures ?? [];
  const selfId: number = item.id;
  function addBaseGame(found: ItemIDName) {
    if (found.id === selfId) return;
    if (currentBases.some((b) => b === found.id)) return;
    setBaseGames([...currentBases, found.id]);
  }
  function removeBaseGame(baseId: number) {
    setBaseGames(currentBases.filter((b) => b !== baseId));
  }

  // render data
  return (
    <>
      {/* Title + Delete button */}
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
        }}
      >
        <Typography
          variant="h5"
          sx={{
            color: "primary.main",
            pb: 2,
            flexGrow: 1,
          }}
        >
          {item.id ? `Edition d'un jeu (${item.id})` : "Nouveau jeu"}
        </Typography>

        {/* Push to the right */}
        <Box sx={{ flexGrow: 1, display: { xs: "none", sm: "block" } }} />

        {/* Delete button */}
        {item.id !== 0 && account?.rights.includes("item_delete") && (
          <>
            <Button
              color="warning"
              loading={deleteBusy}
              onClick={handleSubmit(() => onDelete(item.id))}
            >
              <Icon>delete</Icon>
            </Button>
            <ConfirmDialog />
          </>
        )}
      </Box>

      {!item.id && (
        <Alert severity="info" variant="filled" sx={{ mb: 2 }}>
          Lors de sa création, un jeu est marqué "Retiré de l'emprunt" (le temps pour vous de
          numéroter tranquillement). N'oubliez pas de le réactiver lors de sa mise en rayon.
        </Alert>
      )}

      <FormControl sx={{ width: "100%", py: 2 }}>
        <Box>
          <ImageChooser onImageChange={setPictures} src={currentPictures} />
        </Box>

        {apiError && (
          <Alert severity="error" variant="filled" sx={{ mb: 2 }}>
            {apiError}
          </Alert>
        )}

        <TableContainer>
          <Table
            size="small"
            sx={{
              [`& .${tableCellClasses.root}`]: {
                borderBottom: "none",
              },
            }}
          >
            <TableBody>
              {/* Nom du jeu */}
              <TableRow>
                <TableCell
                  sx={{
                    width: "clamp(10ch, 10vw, 300px)",
                    color: "primary.main",
                  }}
                >
                  Nom
                </TableCell>
                <TableCell>
                  <TextField
                    fullWidth
                    label="Nom"
                    slotProps={{ htmlInput: { maxLength: 128 } }}
                    defaultValue={item.name}
                    spellCheck={true}
                    {...register("name", { required: true, maxLength: 1024 })}
                  />

                  {/* Pour les nouveaux jeux, essaye de trouver des noms similaires */}
                  {!item.id && similarItems.length > 0 && (
                    <Alert severity="warning" sx={{ mt: 1 }}>
                      Jeu{similarItems.length > 1 && "x"} existant{similarItems.length > 1 && "s"}{" "}
                      au nom similaire :
                      <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1, mt: 1 }}>
                        {similarItems.slice(0, 3).map((similar) => (
                          <Chip
                            key={similar.id}
                            label={`[${similar.id}] ${similar.name}`}
                            onClick={() => navigate(`/items/${similar.id}`)}
                          />
                        ))}
                      </Box>
                    </Alert>
                  )}
                </TableCell>
              </TableRow>

              {/* Description du jeu */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Description</TableCell>
                <TableCell>
                  <TextField
                    fullWidth
                    label="Description"
                    spellCheck={true}
                    multiline
                    minRows={2}
                    defaultValue={item.description}
                    {...register("description", { maxLength: 10000 })}
                  />
                </TableCell>
              </TableRow>

              {/* Age pour le jeu */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Age</TableCell>
                <TableCell>
                  <FormControl fullWidth>
                    <InputLabel>Age</InputLabel>
                    <Select
                      label="Age"
                      defaultValue={item.age}
                      sx={{ minWidth: "200px" }}
                      {...register("age", { min: 0, max: 10, valueAsNumber: true })}
                    >
                      {[0, 2, 4, 6, 8, 10].map((i) => (
                        <MenuItem dense key={i} value={i}>
                          <AgeChip age={i} size="medium" />
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                </TableCell>
              </TableRow>

              {/* Contenu du jeu */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Contenu</TableCell>
                <TableCell>
                  <TextField
                    fullWidth
                    label="Contenu"
                    placeholder="Une ligne par objet ou groupe d'objet"
                    helperText="Une ligne par objet ou groupe d'objet"
                    spellCheck={true}
                    multiline
                    defaultValue={item.content ? item.content.join("\n") : []}
                    {...register("content")}
                  />
                </TableCell>
              </TableRow>

              {/* Categories */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Catégories</TableCell>
                <TableCell>
                  <FormControl fullWidth>
                    <InputLabel>Catégories</InputLabel>
                    <Select
                      label="Catégories"
                      multiple
                      defaultValue={item.categories || []}
                      sx={{ minWidth: "200px" }}
                      MenuProps={{
                        sx: {
                          "&& .Mui-selected": {
                            backgroundColor: "#556cd640",
                          },
                        },
                      }}
                      {...register("categories")}
                    >
                      {categories &&
                        Array.from(categories, ([id, name]) => (
                          <MenuItem key={id} value={id}>
                            {name}
                          </MenuItem>
                        ))}
                    </Select>
                  </FormControl>
                </TableCell>
              </TableRow>

              {/* Jeux de base (extension) */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Extension de</TableCell>
                <TableCell>
                  <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1, mb: 1 }}>
                    {currentBases.map((b) => (
                      <Chip
                        key={b}
                        label={`[${b}] ${itemName(b)}`}
                        onDelete={() => removeBaseGame(b)}
                      />
                    ))}
                  </Box>
                  <ItemSearch
                    setItem={addBaseGame}
                    excludesIds={[item.id, ...currentBases]}
                    includeLoaned
                  />
                </TableCell>
              </TableRow>

              {/* Durée d'une partie */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Durée de jeu</TableCell>
                <TableCell>
                  <TextField
                    defaultValue={item.gametime}
                    sx={{ minWidth: "200px" }}
                    label="Durée de jeu"
                    type="number"
                    slotProps={{
                      htmlInput: { min: 0, max: 360 },
                      input: { endAdornment: <InputAdornment position="end">min</InputAdornment> },
                    }}
                    {...register("gametime", { min: 0, max: 360, valueAsNumber: true })}
                  />
                </TableCell>
              </TableRow>

              {/* Nombre de joueurs */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Joueurs</TableCell>
                <TableCell>
                  <Controller
                    defaultValue={[item.players_min ?? 1, item.players_max ?? 4] as number[]}
                    control={control}
                    name="players"
                    render={({ field }) => (
                      <Slider
                        {...field}
                        valueLabelDisplay="auto"
                        min={1}
                        max={16}
                        step={1}
                        marks={marks}
                      />
                    )}
                  />
                </TableCell>
              </TableRow>

              {/* Notes */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Notes</TableCell>
                <TableCell>
                  <TextField
                    fullWidth
                    label="Notes"
                    spellCheck={true}
                    multiline
                    defaultValue={item.notes}
                    {...register("notes", { maxLength: 10000 })}
                  />
                </TableCell>
              </TableRow>

              {/* Cases à cocher */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Extra</TableCell>

                <TableCell>
                  {/* Retiré de l'emprunt */}
                  <FormControlLabel
                    control={
                      <Checkbox
                        color="error"
                        defaultChecked={!item.enabled}
                        {...register("disabled")}
                      />
                    }
                    label="Retiré de l'emprunt (Précisez la raison dans 'Notes')"
                  />
                  <br />

                  {/* Jeu d'extérieur */}
                  <FormControlLabel
                    control={<Checkbox defaultChecked={item.outside} {...register("outside")} />}
                    label="Jeu d'extérieur"
                  />
                  <br />

                  {/* Jeu gratuit */}
                  <FormControlLabel
                    control={<Checkbox defaultChecked={item.free ?? false} {...register("free")} />}
                    label="Jeu gratuit (Sans coût)"
                  />
                </TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </TableContainer>

        <Button
          variant="contained"
          fullWidth
          color="secondary"
          loading={editBusy}
          size="large"
          sx={{ mt: "15px", p: 1.5 }}
          onClick={handleSubmit((formdata) => onSubmit(item, formdata))}
        >
          {item.id === 0 ? "Créer" : "Modifier"}
        </Button>

        <Button
          variant="outlined"
          fullWidth
          size="large"
          sx={{ mt: "20px" }}
          onClick={handleSubmit(() => history.back())}
        >
          Annuler
        </Button>
      </FormControl>
    </>
  );
}
