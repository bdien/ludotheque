import { Divider, ListItemIcon, ListItemText, Menu, MenuList, Stack } from "@mui/material";
import Box from "@mui/material/Box";
import Icon from "@mui/material/Icon";
import IconButton from "@mui/material/IconButton";
import MenuItem from "@mui/material/MenuItem";
import Paper from "@mui/material/Paper";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableRow from "@mui/material/TableRow";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import { differenceInWeeks } from "date-fns";
import { forwardRef, useState } from "react";
import { type TableComponents, TableVirtuoso } from "react-virtuoso";
import { Link } from "wouter";
import { navigate } from "wouter/use-browser-location";
import { exportItems } from "../api/calls";
import type { Info, ItemShort } from "../api/generated";
import { useItems } from "../api/hooks";
import { AgeChip } from "../components/age_chip";
import { useGlobalStore } from "../hooks/global_store";
import useSessionStorage from "../hooks/useSessionStorage";

function exportCSV() {
  exportItems().then((txt) => {
    const file = new File(`\ufeff${txt}`.split("\n"), "jeux.csv", {
      type: "text/csv",
    });
    const link = document.createElement("a");
    const url = URL.createObjectURL(file);

    link.href = url;
    link.download = file.name;
    document.body.appendChild(link);
    link.click();

    document.body.removeChild(link);
    window.URL.revokeObjectURL(url);
  });
}

function nameDisplay(item: ItemShort, info: Info) {
  return (
    <Link href={`/items/${item.id}`} style={{ textDecoration: "none" }}>
      <Stack
        direction="row"
        spacing={0.5}
        sx={{
          alignItems: "center",
          color: "primary.main",
          fontSize: 14,
          fontWeight: "500",
        }}
      >
        <Box sx={{ textDecoration: item.enabled ? "" : "line-through" }}>{item.name}</Box>

        {item.bases?.length && (
          <Icon aria-label="Extension" fontSize="small">
            extension
          </Icon>
        )}
        {item.status === "out" && (
          <Icon aria-label="Emprunté" fontSize="small">
            logout
          </Icon>
        )}
        {!item.enabled && (
          <Icon aria-label="Indisponible" fontSize="small" color="warning">
            construction
          </Icon>
        )}
        {item.created_at && differenceInWeeks(new Date(), item.created_at) <= info.item_new && (
          <span
            style={{
              padding: "0.2em 4px",
              fontSize: "0.75em",
              fontWeight: "400",
              borderRadius: "6px",
              backgroundColor: "hsl(50, 100%, 70%)",
              border: "1px solid #DDDDDD",
            }}
          >
            New
          </span>
        )}
      </Stack>
    </Link>
  );
}

function playerDisplay(item: ItemShort) {
  const txt = item.players_min;
  if (item.players_min === item.players_max) return <>{txt}</>;
  if (item.players_max === 99) return <>{txt}+</>;
  return (
    <>
      {item.players_min} - {item.players_max}
    </>
  );
}

const TableComps: TableComponents<ItemShort> = {
  Scroller: forwardRef((props, ref) => <TableContainer component={Paper} {...props} ref={ref} />),
  Table: (props) => <Table {...props} size="small" style={{ borderCollapse: "separate" }} />,
  TableRow: TableRow,
  TableBody: forwardRef<HTMLTableSectionElement>((props, ref) => (
    <TableBody {...props} ref={ref} />
  )),
  EmptyPlaceholder: () => (
    <tbody>
      <tr>
        <td colSpan={4}>
          <Box sx={{ mx: "auto", textAlign: "center" }}>
            <Icon sx={{ opacity: 0.1, fontSize: "min(30vw, 200px)", mt: 4 }}>info</Icon>
            <br />
            Pas de jeu trouvé, vérifiez votre recherche.
          </Box>
        </td>
      </tr>
    </tbody>
  ),
};

interface ItemListFilters {
  text: string;
  age: boolean[];
  outside: boolean;
  regular: boolean;
  disabled: boolean;
}

export function ItemList() {
  const { account, info } = useGlobalStore();
  const { items } = useItems();
  const [filter, setFilter] = useSessionStorage<ItemListFilters>("itemSearchFilters", {
    text: "",
    age: [false, false, false, false, false, false],
    outside: false,
    regular: false,
    disabled: true,
  });

  // Filter menu
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);
  const filterMenuOpened = Boolean(anchorEl);
  const filterMenuOpen = (event: React.MouseEvent<HTMLButtonElement>) => {
    setAnchorEl(event.currentTarget);
  };
  const filterMenuClose = () => {
    setAnchorEl(null);
  };

  if (!items) return <div>Aucun jeu</div>;

  // Filtering
  let displayed = Array.from(items.values());
  if (filter.text) {
    // Remove problematic characters from the search text
    const txt = filter.text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    // Build regexp that will match not only spaces but any characters between words
    const txt_re = RegExp(txt.split(" ").join(".*"), "i");
    displayed = displayed.filter(
      (i) => txt_re.test(i.name) || i.id.toString().includes(filter.text),
    );
  }
  if (filter.regular) {
    displayed = displayed.filter((i) => i.outside);
  }
  if (filter.outside) {
    displayed = displayed.filter((i) => !i.outside);
  }
  [0, 2, 4, 6, 8, 10].forEach((age, index) => {
    if (filter.age[index]) displayed = displayed.filter((i) => i.age !== age);
  });
  if (filter.disabled) {
    displayed = displayed.filter((i) => i.enabled);
  }
  displayed.sort((a, b) => (b.created_at > a.created_at ? 1 : -1));

  return (
    <>
      <Box
        sx={{
          mb: 1,
          display: "flex",
          alignItems: "flex-start",
        }}
      >
        <TextField
          size="small"
          label="Recherche"
          type="search"
          defaultValue={filter.text}
          onChange={(event: React.ChangeEvent<HTMLInputElement>) => {
            setFilter({ ...filter, text: event.target.value });
          }}
          sx={{ flexGrow: 1, backgroundColor: "white", maxWidth: "500px" }}
        />

        {/* Push to the right */}
        <Box sx={{ flexGrow: 1, display: { xs: "none", sm: "block" } }} />

        {/* Nouveau jeu */}
        {account?.rights.includes("item_create") && (
          <Tooltip title="Nouveau jeu">
            <IconButton color="primary" onClick={() => navigate("/items/new")}>
              <Icon>add</Icon>
            </IconButton>
          </Tooltip>
        )}

        {/* Filter Menu */}
        <IconButton color="primary" onClick={filterMenuOpen}>
          <Icon>filter_alt</Icon>
        </IconButton>
        <Menu anchorEl={anchorEl} open={filterMenuOpened} onClose={filterMenuClose}>
          <MenuList dense>
            <MenuItem
              onClick={() => {
                setFilter({ ...filter, regular: !filter.regular });
              }}
              key="filter_regular"
            >
              <ListItemIcon>
                <Icon>{!filter.regular ? "checked" : ""}</Icon>
              </ListItemIcon>
              Jeux de société
            </MenuItem>
            <MenuItem
              onClick={() => {
                setFilter({ ...filter, outside: !filter.outside });
              }}
              key="filter_outside"
            >
              <ListItemIcon>
                <Icon>{!filter.outside ? "checked" : ""}</Icon>
              </ListItemIcon>
              Jeux d'extérieur
            </MenuItem>

            <Divider />

            {[0, 2, 4, 6, 8, 10].map((i, index) => (
              <MenuItem
                onClick={() => {
                  filter.age[index] = !filter.age[index];
                  setFilter({ ...filter, age: filter.age });
                }}
                key={`filter_age${i}`}
              >
                <ListItemIcon>
                  <Icon>{!filter.age[index] ? "checked" : ""}</Icon>
                </ListItemIcon>
                <AgeChip age={i} />
              </MenuItem>
            ))}

            <Divider />

            <MenuItem
              onClick={() => {
                setFilter({ ...filter, disabled: !filter.disabled });
              }}
              key="filter_disabled"
            >
              <ListItemIcon>
                <Icon>{!filter.disabled ? "check" : ""}</Icon>
              </ListItemIcon>
              <ListItemText>Afficher indisponibles</ListItemText>
            </MenuItem>
          </MenuList>
        </Menu>

        {/* Export CSV */}
        {account?.rights.includes("item_manage") && (
          <Tooltip title="Exporter en CSV" sx={{ display: { xs: "none", sm: "block" } }}>
            <IconButton color="primary" onClick={exportCSV}>
              <Icon>file_download</Icon>
            </IconButton>
          </Tooltip>
        )}
      </Box>

      <TableVirtuoso
        data={displayed}
        components={TableComps}
        initialTopMostItemIndex={parseInt(sessionStorage.getItem("itemSearchIndex") ?? "0", 10)}
        rangeChanged={(range) => {
          sessionStorage.setItem("itemSearchIndex", range.startIndex.toString());
        }}
        fixedHeaderContent={() => (
          <TableRow sx={{ background: "#F9FBFC" }}>
            <TableCell sx={{ textAlign: "right", color: "#6B7582" }}>#</TableCell>
            <TableCell sx={{ p: 0.5, color: "#6B7582" }}>Nom</TableCell>
            <TableCell
              sx={{
                width: "clamp(40px, 8vw, 240px)",
                textAlign: "center",
                color: "#6B7582",
              }}
            >
              <Icon>people_alt</Icon>
            </TableCell>
            <TableCell
              sx={{
                maxWidth: "clamp(50px, 10vw, 240px)",
                textAlign: "center",
                color: "#6B7582",
                p: 0.75,
              }}
            >
              Age
            </TableCell>
          </TableRow>
        )}
        itemContent={(_index, row) => (
          <>
            <TableCell
              sx={{
                width: "clamp(56px, 10vw, 90px)",
                py: 1.2,
                textAlign: "right",
              }}
            >
              {row.id}
            </TableCell>
            <TableCell sx={{ p: 0 }}>{nameDisplay(row, info)}</TableCell>
            <TableCell sx={{ p: 0, textAlign: "center" }}>{playerDisplay(row)}</TableCell>
            <TableCell sx={{ textAlign: "center", p: 0, pr: 0.5 }}>
              <AgeChip age={row.age || 0} />
            </TableCell>
          </>
        )}
      />
    </>
  );
}
