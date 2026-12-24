"use client";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="headline" role="alert">
      <h1>This world broke</h1>
      <p>Something went wrong while drawing it. <button type="button" onClick={reset}>Try again</button></p>
    </div>
  );
}
