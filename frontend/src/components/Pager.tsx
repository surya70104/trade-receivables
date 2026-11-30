// Previous and Next for long lists.
import { PAGE_SIZE } from "../api";
import { BUTTON_PLAIN } from "./Messages";

export function Pager({
  page,
  total,
  what,
  linkTo,
}: {
  page: number;
  total: number;
  what: string;
  linkTo: (page: number) => string;
}) {
  const first = (page - 1) * PAGE_SIZE + 1;
  const last = Math.min(page * PAGE_SIZE, total);
  const lastPage = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const noun = total === 1 ? what.replace(/s$/, "") : what;
  return (
    <nav aria-label="Pages" className="flex flex-wrap items-center gap-3 text-sm">
      <span>
        {total === 0 || first > total
          ? `${total} ${noun} in total`
          : `Showing ${first} to ${last} of ${total} ${noun}`}
      </span>
      {page > 1 && (
        <a className={BUTTON_PLAIN} href={linkTo(Math.min(page - 1, lastPage))}>
          Previous
        </a>
      )}
      {page < lastPage && (
        <a className={BUTTON_PLAIN} href={linkTo(page + 1)}>
          Next
        </a>
      )}
    </nav>
  );
}
