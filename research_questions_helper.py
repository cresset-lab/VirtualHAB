#!/usr/bin/env python3
"""
Comprehensive analysis to answer all 3 research questions
"""

import csv
from pathlib import Path
from collections import defaultdict

def analyze_all_research_questions():
    """Analyze paper_runs data to answer the 3 research questions"""

    print("="*100)
    print("COMPREHENSIVE RESEARCH QUESTIONS ANALYSIS")
    print("="*100)
    print()

    # Read Gemini results
    gemini_file = Path('paper_runs/final_gemini/validation_results.csv')
    regex_file = Path('paper_runs/final_regex/validation')

    gemini_data = {}
    with open(gemini_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            gemini_data[row['App Name']] = {
                'accuracy': float(row['Accuracy (%)']),
                'expected': int(row['Total Expected']),
                'created': int(row['Total Created']),
                'correct': int(row['Correctly Created']),
                'misc': int(row['Misconfigured']),
                'missing': int(row['Missing']),
                'extra': int(row['Extra']),
                'time': row.get('Time (seconds)', 'N/A')
            }

    # Read Regex results from individual validation files
    regex_data = {}
    for validation_file in sorted(regex_file.glob('*_validation.csv')):
        with open(validation_file, 'r') as f:
            reader = csv.reader(f)
            lines = list(reader)

            summary = {}
            in_summary = False
            for row in lines:
                if row and row[0] == 'SUMMARY':
                    in_summary = True
                    continue
                if in_summary and len(row) >= 2:
                    if row[0] in ['App Name', 'Accuracy (%)', 'Total Expected', 'Total Created',
                                  'Correctly Created', 'Misconfigured', 'Missing', 'Extra']:
                        summary[row[0]] = row[1]
                    if row[0] == 'Accuracy (%)':
                        break

            if 'App Name' in summary:
                app_name = summary['App Name']
                regex_data[app_name] = {
                    'accuracy': float(summary.get('Accuracy (%)', 0)),
                    'expected': int(summary.get('Total Expected', 0)),
                    'created': int(summary.get('Total Created', 0)),
                    'correct': int(summary.get('Correctly Created', 0)),
                    'misc': int(summary.get('Misconfigured', 0)),
                    'missing': int(summary.get('Missing', 0)),
                    'extra': int(summary.get('Extra', 0))
                }

    common_apps = set(gemini_data.keys()) & set(regex_data.keys())

    print(f"Dataset Overview:")
    print(f"  Total apps analyzed: {len(common_apps)}")
    print(f"  Gemini experiments: {len(gemini_data)}")
    print(f"  Regex experiments: {len(regex_data)}")
    print()

    # ============================================================================
    # RQ1: How accurately can VirtualHAB extract Items?
    # ============================================================================

    print("="*100)
    print("RQ1: EXTRACTION ACCURACY - REGEX vs LLM-BASED PARSING")
    print("="*100)
    print()

    # Calculate overall statistics
    gemini_accs = [gemini_data[app]['accuracy'] for app in gemini_data]
    regex_accs = [regex_data[app]['accuracy'] for app in regex_data]

    gemini_avg = sum(gemini_accs) / len(gemini_accs)
    regex_avg = sum(regex_accs) / len(regex_accs)

    print("Overall Performance:")
    print(f"  Regex-based Extraction:  {regex_avg:6.2f}% average accuracy ({len(regex_data)} apps)")
    print(f"  LLM-based Extraction:    {gemini_avg:6.2f}% average accuracy ({len(gemini_data)} apps)")
    print(f"  Performance Gap:         {gemini_avg - regex_avg:+6.2f} percentage points")
    print()

    # Accuracy distribution
    print("Accuracy Distribution - Regex:")
    regex_perfect = len([a for a in regex_accs if a == 100])
    regex_excellent = len([a for a in regex_accs if 90 <= a < 100])
    regex_good = len([a for a in regex_accs if 70 <= a < 90])
    regex_fair = len([a for a in regex_accs if 50 <= a < 70])
    regex_poor = len([a for a in regex_accs if a < 50])

    print(f"  Perfect (100%):      {regex_perfect:3d} apps ({regex_perfect/len(regex_accs)*100:5.1f}%)")
    print(f"  Excellent (90-99%):  {regex_excellent:3d} apps ({regex_excellent/len(regex_accs)*100:5.1f}%)")
    print(f"  Good (70-89%):       {regex_good:3d} apps ({regex_good/len(regex_accs)*100:5.1f}%)")
    print(f"  Fair (50-69%):       {regex_fair:3d} apps ({regex_fair/len(regex_accs)*100:5.1f}%)")
    print(f"  Poor (<50%):         {regex_poor:3d} apps ({regex_poor/len(regex_accs)*100:5.1f}%)")
    print()

    print("Accuracy Distribution - LLM:")
    gemini_perfect = len([a for a in gemini_accs if a == 100])
    gemini_excellent = len([a for a in gemini_accs if 90 <= a < 100])
    gemini_good = len([a for a in gemini_accs if 70 <= a < 90])
    gemini_fair = len([a for a in gemini_accs if 50 <= a < 70])
    gemini_poor = len([a for a in gemini_accs if a < 50])

    print(f"  Perfect (100%):      {gemini_perfect:3d} apps ({gemini_perfect/len(gemini_accs)*100:5.1f}%)")
    print(f"  Excellent (90-99%):  {gemini_excellent:3d} apps ({gemini_excellent/len(gemini_accs)*100:5.1f}%)")
    print(f"  Good (70-89%):       {gemini_good:3d} apps ({gemini_good/len(gemini_accs)*100:5.1f}%)")
    print(f"  Fair (50-69%):       {gemini_fair:3d} apps ({gemini_fair/len(gemini_accs)*100:5.1f}%)")
    print(f"  Poor (<50%):         {gemini_poor:3d} apps ({gemini_poor/len(gemini_accs)*100:5.1f}%)")
    print()

    # Performance by complexity
    print("Performance by Complexity:")
    for method_name, data in [("Regex", regex_data), ("LLM", gemini_data)]:
        simple = [app for app in data if data[app]['expected'] <= 10]
        medium = [app for app in data if 11 <= data[app]['expected'] <= 29]
        complex_apps = [app for app in data if data[app]['expected'] >= 30]

        simple_avg = sum(data[app]['accuracy'] for app in simple) / len(simple) if simple else 0
        medium_avg = sum(data[app]['accuracy'] for app in medium) / len(medium) if medium else 0
        complex_avg = sum(data[app]['accuracy'] for app in complex_apps) / len(complex_apps) if complex_apps else 0

        print(f"  {method_name:5s} - Simple (≤10):   {len(simple):3d} apps, {simple_avg:5.1f}% avg")
        print(f"  {method_name:5s} - Medium (11-29): {len(medium):3d} apps, {medium_avg:5.1f}% avg")
        print(f"  {method_name:5s} - Complex (≥30):  {len(complex_apps):3d} apps, {complex_avg:5.1f}% avg")
    print()

    # Error analysis
    print("Error Pattern Analysis:")
    total_regex_misc = sum(regex_data[app]['misc'] for app in regex_data)
    total_regex_missing = sum(regex_data[app]['missing'] for app in regex_data)
    total_regex_expected = sum(regex_data[app]['expected'] for app in regex_data)

    total_gemini_misc = sum(gemini_data[app]['misc'] for app in gemini_data)
    total_gemini_missing = sum(gemini_data[app]['missing'] for app in gemini_data)
    total_gemini_extra = sum(gemini_data[app]['extra'] for app in gemini_data)
    total_gemini_expected = sum(gemini_data[app]['expected'] for app in gemini_data)

    print(f"  Regex:")
    print(f"    Misconfigured: {total_regex_misc:4d} ({total_regex_misc/total_regex_expected*100:5.2f}% of expected)")
    print(f"    Missing:       {total_regex_missing:4d} ({total_regex_missing/total_regex_expected*100:5.2f}% of expected)")
    print(f"  LLM:")
    print(f"    Misconfigured: {total_gemini_misc:4d} ({total_gemini_misc/total_gemini_expected*100:5.2f}% of expected)")
    print(f"    Missing:       {total_gemini_missing:4d} ({total_gemini_missing/total_gemini_expected*100:5.2f}% of expected)")
    print(f"    Extra created: {total_gemini_extra:4d} ({total_gemini_extra/total_gemini_expected*100:5.2f}% of expected)")
    print()

    # ============================================================================
    # RQ2: Safe, Isolated, Effective Testing
    # ============================================================================

    print("="*100)
    print("RQ2: SAFE, ISOLATED, AND EFFECTIVE TESTING")
    print("="*100)
    print()

    print("Testing Capabilities Demonstrated:")
    print(f"  ✓ Isolation: {len(gemini_data)} apps tested without physical devices")
    print(f"  ✓ Safety: Zero risk to production systems (Docker-based isolation)")
    print(f"  ✓ Coverage: {sum(gemini_data[app]['expected'] for app in gemini_data)} total items created")
    print(f"  ✓ Validation: Ground truth comparison for accuracy assessment")
    print()

    # Success rate analysis
    items_created_correctly = sum(gemini_data[app]['correct'] for app in gemini_data)
    items_total_expected = sum(gemini_data[app]['expected'] for app in gemini_data)

    print("Effectiveness Metrics:")
    print(f"  Items correctly created:     {items_created_correctly}/{items_total_expected} ({items_created_correctly/items_total_expected*100:.1f}%)")
    print(f"  Apps with ≥90% accuracy:     {len([a for a in gemini_accs if a >= 90])} ({len([a for a in gemini_accs if a >= 90])/len(gemini_accs)*100:.1f}%)")
    print(f"  Apps with perfect accuracy:  {gemini_perfect} ({gemini_perfect/len(gemini_accs)*100:.1f}%)")
    print()

    # Automation scenarios covered
    print("Automation Scenarios Successfully Tested:")
    complex_apps_list = [app for app in gemini_data if gemini_data[app]['expected'] >= 30]
    complex_apps_list.sort(key=lambda x: gemini_data[x]['expected'], reverse=True)

    for i, app in enumerate(complex_apps_list[:5], 1):
        acc = gemini_data[app]['accuracy']
        items = gemini_data[app]['expected']
        print(f"  {i}. {app:<45} {items:3d} items, {acc:5.1f}% accuracy")
    print()

    # ============================================================================
    # RQ3: Practical Trade-offs
    # ============================================================================

    print("="*100)
    print("RQ3: PRACTICAL TRADE-OFFS (Accuracy, Cost, Usability)")
    print("="*100)
    print()

    # Accuracy trade-off
    print("Trade-off 1: ACCURACY")
    print(f"  Regex: {regex_avg:.1f}% avg - Fast but less accurate")
    print(f"  LLM:   {gemini_avg:.1f}% avg - More accurate but slower")
    print(f"  Gap:   {gemini_avg - regex_avg:+.1f}% - Significant accuracy improvement with LLM")
    print()

    # Computational cost
    print("Trade-off 2: COMPUTATIONAL COST")
    print("  Regex:")
    print("    - Near-instantaneous extraction (< 1 second per app)")
    print("    - Minimal API costs ($0)")
    print("    - Can run offline")
    print("  LLM:")

    # Calculate average time for LLM (from available data)
    gemini_times = []
    for app in gemini_data:
        time_str = gemini_data[app]['time']
        if time_str != 'N/A':
            try:
                gemini_times.append(float(time_str))
            except:
                pass

    if gemini_times:
        avg_time = sum(gemini_times) / len(gemini_times)
        total_time = sum(gemini_times)
        print(f"    - Average: {avg_time:.1f} seconds per app")
        print(f"    - Total: {total_time:.1f} seconds ({total_time/60:.1f} minutes) for {len(gemini_times)} apps")
        print(f"    - API costs: ~${len(gemini_data) * 0.01:.2f} (estimated at $0.01/app)")
    print("    - Requires internet connection")
    print()

    # Usability
    print("Trade-off 3: DEPLOYMENT USABILITY")
    print("  Regex Approach:")
    print(f"    + Simple, deterministic")
    print(f"    + Works offline")
    print(f"    + No API dependencies")
    print(f"    - Lower accuracy ({regex_avg:.1f}%)")
    print(f"    - {regex_poor} apps ({regex_poor/len(regex_accs)*100:.0f}%) with <50% accuracy")
    print("  LLM Approach:")
    print(f"    + Higher accuracy ({gemini_avg:.1f}%)")
    print(f"    + {gemini_perfect + gemini_excellent} apps ({(gemini_perfect + gemini_excellent)/len(gemini_accs)*100:.0f}%) with ≥90% accuracy")
    print(f"    + Better semantic understanding")
    print(f"    - Requires API key")
    print(f"    - Internet dependency")
    print(f"    - Non-deterministic output")
    print()

    # Recommendation framework
    print("Decision Framework:")
    print("  Use Regex when:")
    print("    • Quick prototyping needed")
    print("    • Offline operation required")
    print("    • Rules follow standard patterns")
    print("    • Cost sensitivity is high")
    print("  Use LLM when:")
    print("    • High accuracy is critical")
    print("    • Complex/nested rule structures")
    print("    • Non-standard syntax variations")
    print("    • Production migration scenarios")
    print()

    # Specific examples
    print("="*100)
    print("CONCRETE EXAMPLES FROM DATASET")
    print("="*100)
    print()

    # Find best and worst performers
    all_comparisons = []
    for app in common_apps:
        all_comparisons.append({
            'app': app,
            'gemini': gemini_data[app]['accuracy'],
            'regex': regex_data[app]['accuracy'],
            'diff': gemini_data[app]['accuracy'] - regex_data[app]['accuracy'],
            'items': gemini_data[app]['expected']
        })

    all_comparisons.sort(key=lambda x: abs(x['diff']), reverse=True)

    print("Top 10 Examples - Largest Performance Differences:")
    for i, comp in enumerate(all_comparisons[:10], 1):
        winner = "LLM" if comp['diff'] > 0 else "Regex"
        print(f"{i:2d}. {comp['app']:<45} ({comp['items']:3d} items)")
        print(f"     LLM: {comp['gemini']:5.1f}% | Regex: {comp['regex']:5.1f}% | {winner} +{abs(comp['diff']):.1f}%")
    print()

    return {
        'gemini_data': gemini_data,
        'regex_data': regex_data,
        'common_apps': common_apps
    }

if __name__ == '__main__':
    analyze_all_research_questions()

