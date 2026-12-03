import { Icon } from "@mui/material";
import Typography from "@mui/material/Typography";
import { Link } from "wouter";
import { useUsers } from "../api/hooks";

export function ShortUser({ user_id }: { user_id: number | null }) {
  const { users } = useUsers();

  const user = user_id && users ? users.get(user_id) : null;
  if (!user) {
    if (user_id) return <>Adhérent {user_id}</>;
    return <>Ancien adhérent</>;
  }

  return (
    <Link href={`/users/${user.id}`} style={{ textDecoration: "none" }}>
      <Typography
        color={user.enabled ? "primary" : "warning"}
        component="span"
        sx={{
          cursor: "pointer",
          fontSize: "inherit",
          lineHeight: "inherit",
          fontWeight: "inherit",
          textDecoration: user.enabled ? "" : "line-through",
          display: "flex",
          alignItems: "center",
        }}
      >
        {user.name}
        {user.role === "admin" && <Icon sx={{ fontSize: "1em", ml: 0.2 }}>star</Icon>}
        {user.role === "benevole" && <Icon sx={{ fontSize: "1em", ml: 0.2 }}>star_half</Icon>}
        {user.role === "association" && <Icon sx={{ fontSize: "1em", ml: 0.3 }}>group</Icon>}
      </Typography>
    </Link>
  );
}
