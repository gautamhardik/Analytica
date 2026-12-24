import Link from "next/link";

export default function NotFound() {
  return (
    <div className="headline">
      <h1>Nothing here</h1>
      <p>This address does not match any world. <Link href="/">Go to the marketplace</Link></p>
    </div>
  );
}
