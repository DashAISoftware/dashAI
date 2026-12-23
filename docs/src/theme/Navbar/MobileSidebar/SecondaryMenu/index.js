import React from "react";
import SecondaryMenu from "@theme-original/Navbar/MobileSidebar/SecondaryMenu";
import MobileMenuSettings from "@site/src/components/navbar/MobileMenuSettings";

export default function SecondaryMenuWrapper(props) {
  return (
    <>
      <SecondaryMenu {...props} />
      <MobileMenuSettings />
    </>
  );
}
