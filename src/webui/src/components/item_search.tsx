import Autocomplete from "@mui/material/Autocomplete";
import Box from "@mui/material/Box";
import Icon from "@mui/material/Icon";
import InputAdornment from "@mui/material/InputAdornment";
import TextField from "@mui/material/TextField";
import { debounce } from "@mui/material/utils";
import { useEffect, useState } from "react";
import { searchItem } from "../api/calls";
import type { ItemShort } from "../api/generated";
import { ageColors } from "./age_chip";

// ItemSearch allow to search for items
// Note: It will NOT displayed items already loaned !

interface ItemSearchProps {
  setItem: (params: ItemShort) => void;
  excludesIds: number[];
  // Loaned games are hidden by default (loan cart). Set to find
  // base games when editing extension links.
  includeLoaned?: boolean;
}

export function ItemSearch(props: ItemSearchProps) {
  const [itemChoices, setItemChoices] = useState<ItemShort[]>([]);
  const [itemInput, setItemInput] = useState("");
  const [completeKey, setCompleteKey] = useState("aaa");

  useEffect(() => {
    searchItem(itemInput, props.includeLoaned ?? false).then((res) => {
      setItemChoices(res.filter((i) => !props.excludesIds.includes(i.id)));
    });
  }, [itemInput, props.excludesIds, props.includeLoaned]);

  return (
    <Autocomplete
      disablePortal
      key={completeKey}
      options={itemChoices}
      noOptionsText={itemInput ? "Pas d'objet trouvé" : "Entrez un nom pour chercher"}
      getOptionLabel={(option: ItemShort) => option.name}
      renderOption={({ key, ...optionProps }, option) => (
        <li key={key} {...optionProps}>
          <Box
            sx={{
              borderRadius: 1,
              textAlign: "center",
              px: 0.5,
              width: "3em",
              border: "1px solid lightgrey",
              backgroundColor: ageColors(option.age)[0],
              color: ageColors(option.age)[1],
              mr: 1,
            }}
          >
            {option.id}
          </Box>
          {option.name}
        </li>
      )}
      sx={{ flexGrow: 1 }}
      isOptionEqualToValue={(option, value) => option.id === value.id}
      filterOptions={(x) => x}
      renderInput={(params) => (
        <TextField
          {...params}
          placeholder="Chercher un jeu"
          slotProps={{
            ...params.slotProps,
            input: {
              ...params.slotProps.input,
              startAdornment: (
                <>
                  <InputAdornment position="start" disablePointerEvents>
                    <Icon aria-hidden="true">search</Icon>
                  </InputAdornment>
                  {params.slotProps.input.startAdornment}
                </>
              ),
            },
          }}
        />
      )}
      onChange={async (_event, newValue: ItemShort | null) => {
        if (newValue) {
          props.setItem(newValue);
          setCompleteKey(`${Math.random()}`);
        }
      }}
      onInputChange={debounce((_event, newInputValue) => {
        setItemInput(newInputValue);
      }, 250)}
    />
  );
}
