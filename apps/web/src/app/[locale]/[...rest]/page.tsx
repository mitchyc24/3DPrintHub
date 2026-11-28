import {notFound} from 'next/navigation';

// Any unmatched path under a locale renders the localised not-found page.
export default function CatchAllPage() {
  notFound();
}
