const styles = [
  { id: "contrast_special", label: "反差转场" },
  { id: "god_face_beat", label: "神颜卡点" },
  { id: "high_energy_outfit_change", label: "舞台变装" },
];

type Props = {
  value: string;
  onChange: (value: string) => void;
};

export function StyleSelector({ value, onChange }: Props) {
  return (
    <section className="panel">
      <div className="panelHeader">
        <h2>Step 4 选择风格模板</h2>
      </div>
      <div className="segmented">
        {styles.map((style) => (
          <button key={style.id} className={value === style.id ? "active" : ""} onClick={() => onChange(style.id)}>
            {style.label}
          </button>
        ))}
      </div>
    </section>
  );
}
