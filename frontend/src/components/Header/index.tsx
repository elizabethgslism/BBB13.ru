import React from 'react'
import styles from './header.module.scss'
import LogoIcon from "@/icons/logoIcon";

const Header: React.FC = () => {
  return (
    <header className={styles.header}>
      <div className={styles.logoWrapper}>
        <LogoIcon />
      </div>
    </header>
  )
}

export default Header
