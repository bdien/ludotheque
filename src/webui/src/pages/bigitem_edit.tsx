import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Checkbox from "@mui/material/Checkbox";
import FormControl from "@mui/material/FormControl";
import FormControlLabel from "@mui/material/FormControlLabel";
import Icon from "@mui/material/Icon";
import Slider from "@mui/material/Slider";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell, { tableCellClasses } from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableRow from "@mui/material/TableRow";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useCallback, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { navigate } from "wouter/use-browser-location";
import { createBigItem, deleteBigItem, updateBigItem } from "../api/calls";
import type { BigItem } from "../api/generated";
import { useBigItem, useBigItems } from "../api/hooks";
import { ImageChooser } from "../components/image_chooser";
import { useGlobalStore } from "../hooks/global_store";
import { useConfirm } from "../hooks/useConfirm";

const NEW_ITEM: BigItem = {
  id: 0,
  name: "",
  players_min: 1,
  players_max: 4,
  enabled: true,
  status: "in",
  created_at: new Date().toISOString().slice(0, 10),
};

interface BigItemEditProps {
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
  name: string;
  description: string;
  players: number[];
  content: string;
  notes: string;
  disabled: boolean;
}

export function BigItemEdit(props: BigItemEditProps) {
  const { item: fetchedItem, error, mutate } = useBigItem(props.id);
  // Pas d'id => nouveau jeu : pas de requête, on part des valeurs par défaut.
  const item = fetchedItem ?? (props.id ? undefined : NEW_ITEM);
  const { mutate: mutateItems } = useBigItems();
  const { account } = useGlobalStore();
  const initialItemId = item?.id;
  const [editBusy, setEditBusy] = useState<boolean>(false);
  const [deleteBusy, setDeleteBusy] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);
  // Pictures as edited in the chooser (null = untouched, use server values)
  const [pictures, setPictures] = useState<string[] | null>(null);
  const { register, control, handleSubmit } = useForm<FormValues>();
  const { ConfirmDialog, confirmPromise } = useConfirm(
    "Suppression du grand jeu",
    "Cela supprimera définitivement tout son historique d'emprunts.",
  );

  const onPicturesChange = useCallback((imgs: string[]) => setPictures(imgs), []);

  function onSubmit(data: FormValues) {
    if (!item) return;
    setEditBusy(true);
    setApiError(null);

    // Only send fields exposed by ApiBigItemNew
    const payload: Record<string, unknown> = {
      name: data.name.trim(),
      description: data.description.trim(),
      enabled: !data.disabled,
      players_min: data.players[0],
      players_max: data.players[1],
      content: data.content.trim()
        ? data.content
            .trim()
            .split("\n")
            .map((i) => i.trim())
        : [],
      notes: data.notes.trim(),
    };
    if (pictures !== null) payload.pictures = pictures;

    const promise = initialItemId ? updateBigItem(item.id, payload) : createBigItem(payload);
    promise
      .then((result) => {
        if ("detail" in result) {
          setApiError(String(result.detail));
          return;
        }
        mutate?.();
        mutateItems();
        navigate(`/bigitems/${result.id}`, { replace: true });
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
    deleteBigItem(itemId)
      .then(() => {
        mutateItems();
        navigate("/bigitems", { replace: true });
      })
      .catch((err) => {
        console.error(err);
        setApiError("Erreur de communication");
      })
      .finally(() => setDeleteBusy(false));
  }

  if (error) return <div>Server error: {error.cause}</div>;
  if (!item) return;

  const currentPictures = pictures ?? item.pictures ?? [];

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
          {item.id ? `Edition d'un grand jeu (${item.id})` : "Nouveau grand jeu"}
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
          <ImageChooser onImageChange={onPicturesChange} src={currentPictures} />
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
          onClick={handleSubmit(onSubmit)}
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
