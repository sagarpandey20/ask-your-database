import { useEffect, useState } from "react";

import LandingPage from "./components/LandingPage.jsx";
import Workspace from "./components/Workspace.jsx";

/** Shows the landing page, or the workspace when the address ends in #ask. */
export default function App() {
  const [hash, setHash] = useState(window.location.hash);

  useEffect(() => {
    const update = () => {
      setHash(window.location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);

  return hash === "#ask" ? <Workspace /> : <LandingPage />;
}
