"use client";

import { useEffect, useRef, useState } from "react";

import Icon from "@/components/Icon/Icon";
import { getDiscordInviteUrl, listDiscordChannels } from "@/lib/api";
import type { DiscordGuildOption } from "@/lib/types";
import styles from "./DiscordChannelPicker.module.css";

export type DiscordChannelSelection = {
  guildId: string;
  channelId: string;
  guildName: string;
  channelName: string;
};

type DiscordChannelPickerProps = {
  selectedChannelId?: string | null;
  onSelect: (selection: DiscordChannelSelection | null) => void;
  onLoadError?: () => void;
};

export default function DiscordChannelPicker({
  selectedChannelId = null,
  onSelect,
  onLoadError,
}: DiscordChannelPickerProps) {
  const [guilds, setGuilds] = useState<DiscordGuildOption[] | null>(null);
  const [channelsError, setChannelsError] = useState(false);
  const [loadingChannels, setLoadingChannels] = useState(true);
  const [inviteUrl, setInviteUrl] = useState<string | null>(null);
  const [inviteError, setInviteError] = useState(false);
  // Callers may pass a new callback on every render; reading it through a ref
  // keeps that from reloading the channel list.
  const onLoadErrorRef = useRef(onLoadError);

  useEffect(() => {
    onLoadErrorRef.current = onLoadError;
  }, [onLoadError]);

  useEffect(() => {
    let active = true;
    let request = 0;

    function load(initial: boolean) {
      const current = ++request;
      listDiscordChannels()
        .then((data) => {
          if (!active || current !== request) return;
          setGuilds(data);
          setChannelsError(false);
        })
        .catch(() => {
          if (!active || current !== request || !initial) return;
          setChannelsError(true);
          onLoadErrorRef.current?.();
        })
        .finally(() => {
          if (!active || current !== request || !initial) return;
          setLoadingChannels(false);
        });
    }

    load(true);

    // Discord does not notify this page when the bot is added. Coming back to
    // the tab is what loads the new server's channels.
    function onVisible() {
      if (document.visibilityState === "visible") load(false);
    }

    document.addEventListener("visibilitychange", onVisible);
    return () => {
      active = false;
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  useEffect(() => {
    let active = true;
    getDiscordInviteUrl()
      .then((url) => {
        if (active) setInviteUrl(url);
      })
      .catch(() => {
        if (active) setInviteError(true);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className={styles.picker}>
      {inviteUrl && (
        <div className={styles.invite}>
          <a className={styles.inviteLink} href={inviteUrl} target="_blank" rel="noreferrer">
            Invite the bot to a server
          </a>
          <p className={styles.inviteNote}>
            After Discord adds the bot, come back to this tab. The channel list updates on its own.
          </p>
        </div>
      )}
      {inviteError && (
        <p className={styles.inviteNote} role="alert">
          The bot invite link couldn&apos;t be loaded.
        </p>
      )}
      <ChannelList
        loading={loadingChannels}
        error={channelsError}
        guilds={guilds}
        selectedChannelId={selectedChannelId}
        onSelect={onSelect}
      />
    </div>
  );
}

function ChannelList({
  loading,
  error,
  guilds,
  selectedChannelId,
  onSelect,
}: {
  loading: boolean;
  error: boolean;
  guilds: DiscordGuildOption[] | null;
  selectedChannelId: string | null;
  onSelect: (selection: DiscordChannelSelection | null) => void;
}) {
  if (loading) {
    return <p className={styles.state}>Loading channels…</p>;
  }

  if (error) {
    return (
      <p className={styles.state} role="alert">
        Discord channels couldn&apos;t be loaded. Try refreshing the page.
      </p>
    );
  }

  const channels = guilds?.flatMap((guild) =>
    guild.channels.map((channel) => ({ guild, channel })),
  );

  if (!channels || channels.length === 0) {
    return <p className={styles.state}>No Discord channels are available to the DevSync bot yet.</p>;
  }

  return (
    <div className={styles.options}>
      {channels.map(({ guild, channel }) => {
        const selected = selectedChannelId === channel.id;
        return (
          <button
            key={`${guild.id}:${channel.id}`}
            type="button"
            className={`${styles.option} ${selected ? styles.optionSelected : ""}`}
            onClick={() =>
              onSelect(
                selected
                  ? null
                  : {
                      guildId: guild.id,
                      channelId: channel.id,
                      guildName: guild.name,
                      channelName: channel.name,
                    },
              )
            }
            aria-pressed={selected}
          >
            <span className={styles.sourceIcon}>
              <Icon name={selected ? "hash-16-blue" : "hash-16-gray"} />
            </span>
            <span className={styles.optionCopy}>
              <span className={styles.optionName}># {channel.name}</span>
              <span className={styles.optionMeta}>{guild.name}</span>
            </span>
            <span className={`${styles.radio} ${selected ? styles.radioSelected : ""}`}>
              {selected && <span className={styles.radioDot} />}
            </span>
          </button>
        );
      })}
    </div>
  );
}
