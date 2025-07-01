import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import math
import os
import json

def generate_pie_charts(data_dict, color_map=None, figsize=(15, 10), two_pointer=False, labels_graph={}, labels_legend={}):
    num_charts = len(data_dict)

    # Collect all unique labels for legend
    all_keys = set()
    for sub_dict in data_dict.values():
        all_keys.update(sub_dict.keys())
    all_keys = sorted(list(all_keys))

    if color_map is None:
        colors = plt.cm.Set3.colors
        color_map = {key: colors[i % len(colors)] for i, key in enumerate(all_keys)}

    fig = plt.figure(figsize=figsize)
    gs = gridspec.GridSpec(2, 3, figure=fig)
   
    positions = [
        (0, 0),  # Pie1
        (0, 1),  # Pie2
        (1, 0),  # Pie3
        (1, 1),  # Pie4
        (0, 2),  # Pie5
    ]

    axes = [fig.add_subplot(gs[r, c]) for r, c in positions[:len(data_dict)]]

    for i, (key, sub_dict) in enumerate(data_dict.items()):
        ax = axes[i]

        labels = list(sub_dict.keys())
        values = list(sub_dict.values())
        colors_for_pie = [color_map.get(label, '#888888') for label in labels]

        total = sum(values)
        combined = list(zip(labels, values, colors_for_pie))

        if two_pointer:
            combined.sort(key=lambda x: x[1], reverse=True)
            rearranged = []
            left, right = 0, len(combined) - 1
            while left <= right:
                rearranged.append(combined[left])
                if left != right:
                    rearranged.append(combined[right])
                left += 1
                right -= 1
        else:
            rearranged = sorted(combined, key=lambda x: x[0])

        labels = [item[0] for item in rearranged]
        values = [item[1] for item in rearranged]
        colors_for_pie = [item[2] for item in rearranged]

        wedges, texts = ax.pie(
            values,
            colors=colors_for_pie,
            startangle=90,
            counterclock=False,
            labels=[labels_graph.get(label, label) for label in labels],
            labeldistance=1.05,
            textprops={'fontsize': 9, 'fontweight': 'bold', 'color': 'black'},
            rotatelabels=True  # <--- Ensures labels are rotated perpendicular to arc
        )

        ax.set_title(f'{key}\nTotal: {total}', fontsize=14, fontweight='bold', pad=20)

    for i in range(num_charts, len(axes)):
        axes[i].set_visible(False)

    legend_elements = [
        plt.Rectangle((0, 0), 1, 1, facecolor=color_map.get(key, '#888888'), label=labels_legend.get(key, key))
        for key in all_keys
    ]

    fig.legend(
        handles=legend_elements,
        loc='lower right',        # <--- Legend location adjusted
        bbox_to_anchor=(0.98, 0.02),
        fontsize=10,
        title='Criticidade',
        title_fontsize=12
    )

    plt.tight_layout()
    plt.subplots_adjust(right=0.85, bottom=0.15)  # <--- More space for bottom legend

    os.makedirs('output', exist_ok=True)
    fig.savefig('./output/plot.png', dpi=300, bbox_inches='tight')

    return fig

def generate_individual_pie_charts(data_dict, color_map=None, figsize=(6, 6), two_pointer=False, labels_graph={}, labels_legend={}):
    os.makedirs('output/pies', exist_ok=True)

    all_keys = set()
    for sub_dict in data_dict.values():
        all_keys.update(sub_dict.keys())
    all_keys = sorted(list(all_keys))

    if color_map is None:
        colors = plt.cm.Set3.colors
        color_map = {key: colors[i % len(colors)] for i, key in enumerate(all_keys)}

    for key, sub_dict in data_dict.items():
        fig, ax = plt.subplots(figsize=figsize)

        labels = list(sub_dict.keys())
        values = list(sub_dict.values())
        colors_for_pie = [color_map.get(label, '#888888') for label in labels]
        total = sum(values)

        combined = list(zip(labels, values, colors_for_pie))
        if two_pointer:
            combined.sort(key=lambda x: x[1], reverse=True)
            rearranged = []
            left, right = 0, len(combined) - 1
            while left <= right:
                rearranged.append(combined[left])
                if left != right:
                    rearranged.append(combined[right])
                left += 1
                right -= 1
        else:
            rearranged = sorted(combined, key=lambda x: x[0])

        labels = [item[0] for item in rearranged]
        values = [item[1] for item in rearranged]
        colors_for_pie = [item[2] for item in rearranged]

        wedges, _ = ax.pie(
            values,
            colors=colors_for_pie,
            startangle=90,
            counterclock=False,
            labeldistance=1.2,
        )

        # Add manual labels to control overlap and angle
        for w, label, value in zip(wedges, labels, values):
            ang = (w.theta2 + w.theta1) / 2
            x = math.cos(math.radians(ang))
            y = math.sin(math.radians(ang))
            ax.text(
                x * 1.35,
                y * 1.35,
                f"{labels_graph.get(label, label)}",
                rotation=ang if -90 <= ang <= 90 else ang + 180,
                ha='center', va='center',
                fontsize=9, fontweight='bold', color='black',
                rotation_mode='anchor'
            )

        ax.set_title(f'{key}\nTotal: {total}', fontsize=14, fontweight='bold', pad=40)
        plt.tight_layout()
        fig.savefig(f'./output/pies/{key}.png', dpi=300)
        plt.close(fig)

    # Generate separate legend
    fig, ax = plt.subplots(figsize=(6, 2))
    legend_elements = [
        plt.Rectangle((0, 0), 1, 1, facecolor=color_map.get(k, '#888888'), label=labels_legend.get(k, k))
        for k in all_keys
    ]
    ax.axis('off')
    legend = ax.legend(
        handles=legend_elements,
        loc='center',
        fontsize=10,
        title='Criticidade',
        title_fontsize=12,
        frameon=False,
        ncol=2
    )
    fig.tight_layout()
    fig.savefig('./output/pies/legend.png', dpi=300, bbox_inches='tight')
    plt.close(fig)

def generate_combined_pie_chart(data_dict, color_map=None, figsize=(15, 10), two_pointer=False, labels_graph={}, labels_legend={}):
    num_charts = len(data_dict)

    # Collect all unique labels for legend
    all_keys = set()
    for sub_dict in data_dict.values():
        all_keys.update(sub_dict.keys())
    all_keys = sorted(list(all_keys))

    if color_map is None:
        colors = plt.cm.Set3.colors
        color_map = {key: colors[i % len(colors)] for i, key in enumerate(all_keys)}

    # Set up the figure and grid
    fig = plt.figure(figsize=figsize)
    gs = gridspec.GridSpec(2, 3, figure=fig)
    positions = [
        (0, 0), (0, 1),
        (1, 0), (1, 1),
        (0, 2),  # Center-right position for the fifth chart
    ]

    axes = [fig.add_subplot(gs[r, c]) for r, c in positions[:num_charts]]

    for i, (key, sub_dict) in enumerate(data_dict.items()):
        ax = axes[i]

        labels = list(sub_dict.keys())
        values = list(sub_dict.values())
        colors_for_pie = [color_map.get(label, '#888888') for label in labels]

        total = sum(values)
        combined = list(zip(labels, values, colors_for_pie))

        if two_pointer:
            combined.sort(key=lambda x: x[1], reverse=True)
            rearranged = []
            left, right = 0, len(combined) - 1
            while left <= right:
                rearranged.append(combined[left])
                if left != right:
                    rearranged.append(combined[right])
                left += 1
                right -= 1
        else:
            rearranged = sorted(combined, key=lambda x: x[0])

        labels = [item[0] for item in rearranged]
        values = [item[1] for item in rearranged]
        colors_for_pie = [item[2] for item in rearranged]

        wedges, texts = ax.pie(
            values,
            colors=colors_for_pie,
            startangle=90,
            counterclock=False,
            labels=[labels_graph.get(label, label) for label in labels],
            labeldistance=1.0,
            textprops={'fontsize': 9, 'fontweight': 'bold', 'color': 'black'},
            rotatelabels=True
        )

        for wedge, val in zip(wedges, values):
            angle = (wedge.theta2 + wedge.theta1) / 2
            x = math.cos(math.radians(angle))
            y = math.sin(math.radians(angle))
            ax.text(
                x * 0.85, y * 0.85, str(val),
                ha='center', va='center',
                fontsize=9, fontweight='bold', color='#180533'
            )

        ax.set_title(f'{key}\nTotal: {total}', fontsize=14, fontweight='bold', pad=20)

    # Add a legend in the empty sixth position
    legend_ax = fig.add_subplot(gs[1, 2])
    legend_ax.axis('off')
    legend_elements = [
        plt.Rectangle((0, 0), 1, 1, facecolor=color_map.get(key, '#888888'), label=labels_legend.get(key, key))
        for key in all_keys
    ]
    legend_ax.legend(
        handles=legend_elements,
        loc='center',
        fontsize=10,
        title='Criticidade',
        title_fontsize=12,
        frameon=False
    )

    plt.tight_layout()
    os.makedirs('output', exist_ok=True)
    fig.savefig('./output/all_pies_with_legend.png', dpi=300, bbox_inches='tight')
    plt.close(fig)

    return fig

def generate_combined_pie_chart_with_obs(data_dict, color_map=None, figsize=(15, 10), two_pointer=False, 
                               labels_graph={}, labels_legend={}, obs_text=None, obs_title="OBS"):
    num_charts = len(data_dict)

    # Collect all unique labels for legend
    all_keys = set()
    for sub_dict in data_dict.values():
        all_keys.update(sub_dict.keys())
    all_keys = sorted(list(all_keys))

    if color_map is None:
        colors = plt.cm.Set3.colors
        color_map = {key: colors[i % len(colors)] for i, key in enumerate(all_keys)}

    # Set up the figure and grid
    fig = plt.figure(figsize=figsize)
    gs = gridspec.GridSpec(2, 3, figure=fig)
    positions = [
        (0, 0), (0, 1),
        (1, 0), (1, 1),
        (0, 2),  # Center-right position for the fifth chart
    ]

    axes = [fig.add_subplot(gs[r, c]) for r, c in positions[:num_charts]]

    for i, (key, sub_dict) in enumerate(data_dict.items()):
        ax = axes[i]

        labels = list(sub_dict.keys())
        values = list(sub_dict.values())
        colors_for_pie = [color_map.get(label, '#888888') for label in labels]

        total = sum(values)
        combined = list(zip(labels, values, colors_for_pie))

        if two_pointer:
            combined.sort(key=lambda x: x[1], reverse=True)
            rearranged = []
            left, right = 0, len(combined) - 1
            while left <= right:
                rearranged.append(combined[left])
                if left != right:
                    rearranged.append(combined[right])
                left += 1
                right -= 1
        else:
            rearranged = sorted(combined, key=lambda x: x[0])

        labels = [item[0] for item in rearranged]
        values = [item[1] for item in rearranged]
        colors_for_pie = [item[2] for item in rearranged]

        wedges, texts = ax.pie(
            values,
            colors=colors_for_pie,
            startangle=90,
            counterclock=False,
            labels=[labels_graph.get(label, label) for label in labels],
            labeldistance=1.0,
            textprops={'fontsize': 9, 'fontweight': 'bold', 'color': 'black'},
            rotatelabels=True
        )

        for wedge, val in zip(wedges, values):
            angle = (wedge.theta2 + wedge.theta1) / 2
            x = math.cos(math.radians(angle))
            y = math.sin(math.radians(angle))
            ax.text(
                x * 0.85, y * 0.85, str(val),
                ha='center', va='center',
                fontsize=9, fontweight='bold', color='#180533'
            )

        ax.set_title(f'{key}\nTotal: {total}', fontsize=14, fontweight='bold', pad=20)

    # Create nested gridspec for legend cell
    legend_gs = gridspec.GridSpecFromSubplotSpec(2, 1, subplot_spec=gs[1, 2], height_ratios=[0.7, 0.3])

    # Create legend in top section
    legend_ax = fig.add_subplot(legend_gs[0])
    legend_ax.axis('off')
    legend_elements = [
        plt.Rectangle((0, 0), 1, 1, facecolor=color_map.get(key, '#888888'), label=labels_legend.get(key, key))
        for key in all_keys
    ]
    legend_ax.legend(
        handles=legend_elements,
        loc='center',
        fontsize=10,
        title='Criticidade',
        title_fontsize=12,
        frameon=False
    )

    # Create OBS section in bottom section
    obs_ax = fig.add_subplot(legend_gs[1])
    obs_ax.axis('off')
    
    if obs_text:
        # Add centered title
        obs_ax.text(
            0.5, 0.95,  # Top-center position
            obs_title,
            ha='center',
            va='top',
            fontsize=12,
            # fontweight='bold',
            transform=obs_ax.transAxes
        )
        
        # Prepare observation text (accept list or string)
        body = obs_text if isinstance(obs_text, str) else "\n".join(obs_text)
        
        # Add left-aligned body text
        obs_ax.text(
            0.05, 0.85,  # Left-aligned position (5% from left, 85% from bottom)
            body,
            ha='left',
            va='top',
            fontsize=10,
            # fontstyle='italic',
            color='black',
            transform=obs_ax.transAxes
        )

    plt.tight_layout()
    os.makedirs('output', exist_ok=True)
    fig.savefig('./output/all_pies_with_legend.png', dpi=300, bbox_inches='tight')
    plt.close(fig)

    return fig

# Example usage:
if __name__ == "__main__":
    # Load data from JSON file
    try:
        with open('./data_dump/results.json', 'r', encoding='utf-8-sig') as f:
            sample_data = json.load(f)
        print("Data loaded successfully from ./data_dump/results.json")

        labels_graph = {
            "1": "PUV", "2": "Alto Crít.", "3": "Baixo Crít.",
            "4": "Não Crít.", "5": "Livre Man.", "6": "N/A",
            "NA": "Diversos"
        }
        
        labels_legend = {
            "1": "1: PUV - Ponto Único de Vulnerabilidade", "2": "2: Alto Crítico", "3": "3: Baixo Crítico",
            "4": "4: Não Crítico", "5": "5: Livre de Manutenção", "6": "6: N/A",
            "NA": "Diversos"
        }

        # Generate pie charts
        # fig = generate_pie_charts(sample_data)
        
        # Example with custom color mapping:
        # 1   Muted Deep Rose  #A94442 Serious but less aggressive than red
        # 2   Dusty Terracotta #C78D7E Subdued urgency, warm
        # 3   Warm Taupe       #D4B483 Balanced, neutral, soft alert
        # 4   Pale Sand        #E8D8B9 Gentle, transitional
        # 5   Cool Mist Green  #C8D8C0 Calm and grounded
        # 6   Soft Gray-Blue   #B0C4D6 Cool and tranquil, least critical
        custom_colors_A = {"1": "#A94442", "2": "#C78D7E", "3": "#D4B483",
                         "4": "#E8D8B9", "5": "#C8D8C0", "6": "#B0C4D6",
                         "NA": "#CCCCCC" }

        # 1   Deep Claret     #7B2E2E Serious, rich, subtly commanding
        # 2   Burnt Sienna    #A65E4E Warm, earthy tension
        # 3   Dark Chestnut   #B89464 Balanced with a vintage, muted presence
        # 4   Smoky Beige     #CBB98E Soft but grounded transitional tone
        # 5   Dull Sage       #9BB491 Still calm but with added earthiness
        # 6   Steel Dust Blue #7D9FB2 Understated and serene, fades into background
        custom_colors_B = {"1": "#7B2E2E", "2": "#A65E4E", "3": "#B89464",
                         "4": "#CBB98E", "5": "#9BB491", "6": "#7D9FB2",
                         "NA": "#CCCCCC" }

        # 1   Dusty Rose      #B85654 Keeps seriousness, now more alive
        # 2   Coral Clay      #D29486 Toasty, approachable
        # 3   Golden Wheat    #E2C290 Balanced warmth
        # 4   Pale Apricot    #F1E2C2 Creamy and welcoming
        # 5   Fresh Aloe      #CFE7C9 Inviting, calm and fresh
        # 6   Powder Blue Fog #BFD4E4 Airy and serene
        custom_colors_A2 = {"1": "#B85654", "2": "#D29486", "3": "#E2C290",
                         "4": "#F1E2C2", "5": "#CFE7C9", "6": "#BFD4E4",
                         "NA": "#CCCCCC" }

        # 1   Bordeaux Blush #8F3C3C Still grounded, more expressive
        # 2   Spiced Clay    #BB7260 Warm and gently commanding
        # 3   Honeyed Umber  #CBA167 Muted richness with clarity
        # 4   Sandy Oatmilk  #D9C896 Refined softness, now lighter
        # 5   Sage Tea       #A9C0A0 Harmonious green with new lift
        # 6   Slate Sky      #90AEC0 Cool, calm, more visible
        custom_colors_B2 = {"1": "#8F3C3C", "2": "#BB7260", "3": "#CBA167",
                         "4": "#D9C896", "5": "#A9C0A0", "6": "#90AEC0",
                         "NA": "#CCCCCC" }

        obs = [
            "    Todos os gráficos referem-se apenas à obsolescência",
            "    ETOs: Aprovados",
            "    SMTs: Pendentes de encerramento",
            "    MPs: A instalar",
            "    PSIs: Instaladas",
            "    SMPs: Pendentes"
        ]
        fig = generate_combined_pie_chart_with_obs(data_dict=sample_data, color_map=custom_colors_B2, labels_graph=labels_graph, labels_legend=labels_legend, obs_text=obs, obs_title="OBS")
        
        # Show the plot (optional)
        plt.show()
        
        print("Plot saved to ./output/plot.png")

    except FileNotFoundError:
        print("File ./data_dump/results.bk.noerrors not found.")
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON: {e}")
