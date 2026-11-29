import { useAutoAnimate } from "@formkit/auto-animate/react";
import { Button, Icon } from "@mui/material";
import Box from "@mui/material/Box";
import { useState } from "react";
import { mutate } from "swr";
import { closeLoan, extendLoan } from "../api/calls";
import type { APILoan } from "../api/models";
import { useGlobalStore } from "../hooks/global_store";
import { MiniItem } from "./mini_item";

interface UserLoansProps {
  userId: number;
  loans: APILoan[];
  buttons: boolean;
}

function ModifyLoanButton({
  userId,
  loanId,
  itemId,
  actionfunction,
  text,
}: {
  userId: number;
  loanId: number;
  itemId: number;
  /* biome-ignore lint/suspicious/noExplicitAny: Can be anything */
  actionfunction: (loanId: number) => Promise<any>;
  text: string;
}) {
  const [loading, setLoading] = useState<boolean>(false);
  return (
    <Button
      size="medium"
      variant="outlined"
      loading={loading}
      sx={{ mt: 0.5 }}
      onClick={() => {
        window.umami?.track(`FicheUser: ${text}`);
        setLoading(true);
        actionfunction(loanId)
          .then(() => {
            navigator.vibrate?.(30);
            mutate(`/api/loans/${loanId}`);
            mutate(`/api/items/${itemId}`);
            mutate(`/api/users/${userId}`);
            mutate(`/api/users/${userId}/history`);
            mutate(`/api/users`);
          })
          .finally(() => {
            setLoading(false);
          });
      }}
    >
      {text}
    </Button>
  );
}

export function UserLoans(props: UserLoansProps) {
  const { info, account } = useGlobalStore();
  const today = new Date();
  const [parent] = useAutoAnimate();

  if (props.loans.length === 0)
    return (
      <Box sx={{ mx: "auto", textAlign: "center" }}>
        <Icon sx={{ color: "text.disabled", fontSize: "min(40vw, 250px)", mt: 4 }}>info</Icon>
        <br />
        Pas d'emprunts en cours
      </Box>
    );

  return (
    <Box
      ref={parent}
      sx={{
        display: "flex",
        flexWrap: "wrap",
      }}
    >
      {props.loans?.map((obj) => {
        const objstop = new Date(obj.stop);
        return (
          <MiniItem
            key={obj.id}
            id={obj.item}
            late={objstop <= today}
            subtext={
              "A rendre le " +
              objstop.toLocaleDateString("fr", {
                year: objstop < today ? "numeric" : undefined,
                month: "short",
                day: "numeric",
              })
            }
            button={
              <span style={{ display: "flex", gap: "5px" }}>
                {account.rights.includes("loan_manage") && (
                  <ModifyLoanButton
                    userId={props.userId}
                    loanId={obj.id}
                    itemId={obj.item}
                    actionfunction={closeLoan}
                    text="Rendre"
                  />
                )}
                {(obj.extended || 0) < info.loan.extend_max && !info.summer_mode && (
                  <ModifyLoanButton
                    userId={props.userId}
                    loanId={obj.id}
                    itemId={obj.item}
                    actionfunction={extendLoan}
                    text="Prolonger"
                  />
                )}
              </span>
            }
          />
        );
      })}
    </Box>
  );
}
