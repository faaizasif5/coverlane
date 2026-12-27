import { Loading } from "@/components/notice";
import { Page } from "@/components/page";

/** Shown at once after a click, because the browser has it before the click. */
export default function LoadingPage() {
  return (
    <Page>
      <Loading />
    </Page>
  );
}
