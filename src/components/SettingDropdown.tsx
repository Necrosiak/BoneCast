import { useEffect, useRef } from "react";
import { DialogButton, Focusable, Menu, MenuItem, PanelSectionRow, showContextMenu } from "@decky/ui";
import type { DropdownItemProps, DropdownOption } from "@decky/ui";

// Own the input boundary as well as the popup. Steam's MenuItem turns A into
// a click but leaves the original gamepad event bubbling to the panel behind.
export function consumeDropdownInput(event: any) {
  event?.stopPropagation?.();
  event?.preventDefault?.();
}

export function SettingDropdown({ label, description, rgOptions, selectedOption, onChange, disabled }: DropdownItemProps) {
  const menu = useRef<ReturnType<typeof showContextMenu> | null>(null);
  useEffect(() => () => { menu.current?.Hide(); menu.current = null; }, []);
  const flat = (options: DropdownOption[]): any[] => options.flatMap(o => o.options ? flat(o.options) : [o]);
  const choices = flat(rgOptions);
  const selected = choices.find(o => o.data === selectedOption);
  const close = (e?: any) => { consumeDropdownInput(e); menu.current?.Hide(); menu.current = null; };
  const open = (event: any) => {
    consumeDropdownInput(event);
    if (disabled) return;
    menu.current?.Hide();
    menu.current = showContextMenu(
      <Focusable flow-children="column" onOKButton={consumeDropdownInput} onCancelButton={close}>
        <Menu label={typeof label === "string" ? label : ""} onCancel={close}>
          {choices.map((option, i) => <MenuItem key={i} selected={option.data === selectedOption}
            onSelected={(e: any) => { consumeDropdownInput(e); close(); onChange?.(option); }}>
            {option.label}
          </MenuItem>)}
        </Menu>
      </Focusable>, event?.currentTarget,
      { bFitToWindow: true, bMatchWidth: true });
  };
  return <PanelSectionRow><div style={{ width: "100%", padding: "8px 0" }}>
    <div style={{ marginBottom: 6 }}>{label}</div>
    {description && <div style={{ fontSize: 12, opacity: .65, marginBottom: 8 }}>{description}</div>}
    <DialogButton disabled={disabled} onClick={open} aria-label={typeof label === "string" ? label : undefined}
      style={{ width: "100%" }}>{selected?.label ?? "—"} ▾</DialogButton>
  </div></PanelSectionRow>;
}
