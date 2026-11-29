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
import ToggleButton from "@mui/material/ToggleButton";
import Typography from "@mui/material/Typography";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { navigate } from "wouter/use-browser-location";
import { createItem, deleteItem, updateItem } from "../api/calls";
import { useCategories, useItem, useItems } from "../api/hooks";
import type { ItemBaseLink, ItemModel } from "../api/models";
import { AgeChip } from "../components/age_chip";
import { ImageChooser } from "../components/image_chooser";
import { ItemSearch } from "../components/item_search";
import { useGlobalStore } from "../hooks/global_store";
import { useConfirm } from "../hooks/useConfirm";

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
  big: boolean;
  outside: boolean;
  disabled: boolean;
  content: string;
  notes: string;
}

export function ItemEdit(props: ItemEditProps) {
  const { item, error, mutate } = useItem(props.id);
  const { mutate: mutateItems } = useItems();
  const [editBusy, setEditBusy] = useState<boolean>(false);
  const [deleteBusy, setDeleteBusy] = useState<boolean>(false);
  const initialItemId = item?.id;
  const { categories } = useCategories();
  const [autoId, setAutoId] = useState<boolean>(true);
  const [apiError, setApiError] = useState<string | null>(null);
  // Base games (null = untouched, keep server links as-is on save)
  const [baseGames, setBaseGames] = useState<ItemBaseLink[] | null>(null);
  const { register, control, handleSubmit } = useForm<FormValues>();
  const { account } = useGlobalStore();
  const { ConfirmDialog, confirmPromise } = useConfirm(
    "Suppression du jeu",
    "Cela supprimera définitivement tout son historique d'emprunts.",
  );

  function onSubmit(item: ItemModel, data: FormValues) {
    setEditBusy(true);
    setApiError(null);

    // Prepare data
    item.id ||= data.id;
    item.players_min = data.players[0];
    item.players_max = data.players[1];
    item.name = data.name.trim();
    item.description = data.description.trim();
    if (Array.isArray(data.categories)) item.categories = data.categories;
    else item.categories = (data.categories as string).split(",").map((i) => parseInt(i, 10));
    item.age = data.age;
    item.gametime = data.gametime;
    item.big = data.big;
    item.outside = data.outside;
    item.enabled = !data.disabled;
    item.notes = data.notes.trim();
    item.content = data.content.trim()
      ? data.content
          .trim()
          .split("\n")
          .map((i) => i.trim())
      : [];

    // Base game links: only send when edited (null = untouched)
    const payload: Record<string, unknown> = { ...item };
    if (baseGames === null) {
      delete payload.bases;
    } else {
      payload.bases = baseGames.map((b) => b.id);
    }

    // Update or create user
    const promise = initialItemId ? updateItem(item.id ?? 0, payload) : createItem(payload);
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

  const currentBases: ItemBaseLink[] = baseGames ?? item.bases ?? [];
  const selfId: number = item.id;
  function addBaseGame(found: ItemModel) {
    if (found.id === selfId) return;
    if (currentBases.some((b) => b.id === found.id)) return;
    setBaseGames([...currentBases, { id: found.id, name: found.name }]);
  }
  function removeBaseGame(baseId: number) {
    setBaseGames(currentBases.filter((b) => b.id !== baseId));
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

      <FormControl sx={{ width: "100%", py: 2 }}>
        <Box>
          <ImageChooser
            onImageChange={(imgs) => {
              item.pictures = imgs;
            }}
            src={item.pictures}
          />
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
              {/* Numéro du jeu */}
              <TableRow>
                <TableCell
                  sx={{
                    width: "clamp(10ch, 10vw, 300px)",
                    color: "primary.main",
                  }}
                >
                  Numéro
                </TableCell>
                <TableCell style={{ display: "flex" }}>
                  {item?.id ? (
                    <TextField label="Numéro du Jeu" type="number" value={item.id} disabled />
                  ) : (
                    <>
                      <ToggleButton
                        color="primary"
                        value="check"
                        selected={autoId}
                        onChange={() => {
                          setAutoId(!autoId);
                        }}
                        sx={{ py: 1.8 }}
                      >
                        Auto
                      </ToggleButton>
                      {!autoId && (
                        <TextField
                          type="number"
                          {...register("id")}
                          sx={{ ml: 2, flexGrow: "1", width: "120px" }}
                        />
                      )}
                    </>
                  )}
                </TableCell>
              </TableRow>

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
                    {...register("name")}
                  />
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
                    {...register("description")}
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
                      {...register("age")}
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
                        key={b.id}
                        label={`[${b.id}] ${b.name}`}
                        onDelete={() => removeBaseGame(b.id)}
                      />
                    ))}
                  </Box>
                  <ItemSearch
                    setItem={addBaseGame}
                    excludesIds={[item.id, ...currentBases.map((b) => b.id)]}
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
                    {...register("gametime")}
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
                    {...register("notes")}
                  />
                </TableCell>
              </TableRow>

              {/* Cases à cocher */}
              <TableRow>
                <TableCell sx={{ color: "primary.main" }}>Extra</TableCell>
                <TableCell>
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
                  <FormControlLabel
                    control={<Checkbox defaultChecked={item.outside} {...register("outside")} />}
                    label="Jeu d'extérieur"
                  />
                  <br />
                  <FormControlLabel
                    control={<Checkbox defaultChecked={item.big} {...register("big")} />}
                    label="Jeu surdimensionné"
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
