import Box from "@mui/material/Box";
import Skeleton from "@mui/material/Skeleton";
import Typography from "@mui/material/Typography";
import { Link } from "wouter";
import type { UserHistoryLoan } from "../api/generated";
import { useItem } from "../api/hooks";

interface MiniItemHistoryProps {
  loan: UserHistoryLoan;
}

export function MiniItemHistory(props: MiniItemHistoryProps) {
  const { item, error } = useItem(props.loan.item);

  if (error)
    return (
      <Box
        sx={{
          display: "flex",
          height: "clamp(100px, 15vw, 120px)",
          width: "min(100%, 450px)",
          mb: 1,
          p: 0.5,
        }}
      >
        <div style={{ width: "40%" }}>
          <img
            style={{
              height: "100%",
              width: "100%",
              objectFit: "contain",
            }}
            src="/storage/thumb/notavailable.png"
            alt={`Aperçu non disponible`}
            aria-hidden="true"
          />
        </div>
        <div style={{ width: "60%", marginLeft: "10px" }}>
          <Typography
            component="div"
            sx={{
              fontWeight: 600,
            }}
          >
            Jeu supprimé ({props.loan.item})
          </Typography>
        </div>
      </Box>
    );

  const picture = item?.pictures?.length ? item.pictures[0] : "../../notavailable.webp";

  // render data
  return (
    <Box
      sx={{
        display: "flex",
        height: "clamp(100px, 15vw, 120px)",
        width: "min(100%, 450px)",
        mb: 1,
        p: 0.5,
      }}
    >
      <div style={{ width: "40%" }}>
        {item ? (
          <Link href={`/items/${props.loan.item}`}>
            <img
              style={{
                height: "100%",
                width: "100%",
                borderRadius: "10px",
                filter: "drop-shadow(3px 6px 8px rgba(0,0,0,0.3))",
                objectFit: "contain",
              }}
              src={`/storage/thumb/${picture}`}
              loading="lazy"
              alt={`Aperçu du jeu`}
              aria-hidden="true"
            />
          </Link>
        ) : (
          <Skeleton sx={{ bgcolor: "grey.200" }} variant="rounded" width="100%" height="100%" />
        )}
      </div>
      <div style={{ width: "60%", marginLeft: "10px" }}>
        {item ? (
          <>
            <Typography
              component="div"
              sx={{
                fontWeight: 600,
              }}
            >
              <Link href={`/items/${props.loan.item}`} style={{ textDecoration: "none" }}>
                {item.name} ({props.loan.item})
              </Link>
            </Typography>
            <Typography
              variant="subtitle2"
              sx={{
                color: "text.secondary",
              }}
            >
              {new Date(props.loan.start).toLocaleDateString(undefined, {
                year: "numeric",
                month: "short",
                day: "numeric",
              })}
              {" → "}
              {new Date(props.loan.stop).toLocaleDateString(undefined, {
                year: "numeric",
                month: "short",
                day: "numeric",
              })}
            </Typography>
          </>
        ) : (
          <>
            <Skeleton sx={{ bgcolor: "grey.200" }} />
            <Skeleton sx={{ bgcolor: "grey.200" }} />
          </>
        )}
      </div>
    </Box>
  );
}
